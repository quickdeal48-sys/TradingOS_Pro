import pandas as pd
import yfinance as yf
import psycopg2
from psycopg2.extras import execute_batch
from datetime import timedelta

DB = {
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
    "host": "127.0.0.1",
    "port": 5433
}

BATCH_SIZE = 1000


def get_conn():
    return psycopg2.connect(**DB)


def get_indexes():
    conn = get_conn()

    df = pd.read_sql(
        """
        SELECT yahoo_symbol, index_name
        FROM research.index_master
        WHERE active=true
        ORDER BY index_name
        """,
        conn
    )

    conn.close()
    return df


def get_last_date(index_name):
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT MAX(trade_date)
        FROM research.index_eod
        WHERE index_name=%s
        """,
        (index_name,)
    )

    d = cur.fetchone()[0]

    cur.close()
    conn.close()

    return d


def insert_rows(df):
    if df.empty:
        return 0

    rows = list(
        df[
            [
                "index_name",
                "trade_date",
                "open",
                "high",
                "low",
                "close",
                "volume",
                "turnover",
                "source_file"
            ]
        ].itertuples(index=False, name=None)
    )

    sql = """
    INSERT INTO research.index_eod
    (
        index_name,
        trade_date,
        open,
        high,
        low,
        close,
        volume,
        turnover,
        source_file
    )
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT(index_name, trade_date)
    DO UPDATE SET
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        volume = EXCLUDED.volume,
        turnover = EXCLUDED.turnover,
        source_file = EXCLUDED.source_file;
    """

    conn = get_conn()
    cur = conn.cursor()

    execute_batch(cur, sql, rows, page_size=BATCH_SIZE)

    conn.commit()

    cur.close()
    conn.close()

    return len(rows)


def normalize_yahoo_df(df, index_name):
    df = df.reset_index()

    new_cols = []

    for c in df.columns:
        if isinstance(c, tuple):
            new_cols.append(str(c[0]).strip())
        else:
            new_cols.append(str(c).strip())

    df.columns = new_cols

    cols = {
        str(c).strip().lower(): c
        for c in df.columns
    }

    date_col = None
    for key in ["date", "datetime", "index"]:
        if key in cols:
            date_col = cols[key]
            break

    if date_col is None:
        print("NO DATE COLUMN:", df.columns.tolist())
        return pd.DataFrame()

    required = ["open", "high", "low", "close", "volume"]

    for r in required:
        if r not in cols:
            print("MISSING COLUMN:", r, df.columns.tolist())
            return pd.DataFrame()

    out = pd.DataFrame(index=df.index)

    out["index_name"] = [str(index_name).strip()] * len(df)

    out["trade_date"] = pd.to_datetime(
        df[date_col],
        errors="coerce"
    ).dt.date

    out["open"] = pd.to_numeric(df[cols["open"]], errors="coerce")
    out["high"] = pd.to_numeric(df[cols["high"]], errors="coerce")
    out["low"] = pd.to_numeric(df[cols["low"]], errors="coerce")
    out["close"] = pd.to_numeric(df[cols["close"]], errors="coerce")

    out["volume"] = (
        pd.to_numeric(df[cols["volume"]], errors="coerce")
        .fillna(0)
        .astype("int64")
    )

    out["turnover"] = 0.0
    out["source_file"] = "YAHOO_INCREMENTAL"

    out = out.dropna(
        subset=[
            "index_name",
            "trade_date",
            "open",
            "high",
            "low",
            "close"
        ]
    )

    return out


def refresh_index(yahoo_symbol, index_name):
    index_name = str(index_name).strip()

    last_date = get_last_date(index_name)

    print("\n--------------------------------")
    print("INDEX:", index_name)
    print("YAHOO:", yahoo_symbol)
    print("LAST DATE:", last_date)

    if last_date is None:
        start_date = "1990-01-01"
    else:
        start_date = (
            pd.Timestamp(last_date) + timedelta(days=1)
        ).strftime("%Y-%m-%d")

    print("FETCH FROM:", start_date)

    df = yf.download(
        yahoo_symbol,
        start=start_date,
        auto_adjust=False,
        progress=False
    )

    if df.empty:
        print("NO NEW DATA")
        return 0

    out = normalize_yahoo_df(df, index_name)

    if out.empty:
        print("NORMALIZED EMPTY")
        return 0

    print("PRE-INSERT CHECK:")
    print(out[["index_name", "trade_date"]].head(3).to_string())
    print("UNIQUE INDEX:", out["index_name"].unique())

    inserted = insert_rows(out)

    print("INSERTED:", inserted)

    return inserted


def main():
    indexes = get_indexes()

    print("INDEX MASTER:")
    print(indexes.to_string(index=False))

    total = 0

    for _, r in indexes.iterrows():
        total += refresh_index(
            r["yahoo_symbol"],
            r["index_name"]
        )

    print("\n===================")
    print("TOTAL INSERTED:", total)
    print("===================")


if __name__ == "__main__":
    main()
