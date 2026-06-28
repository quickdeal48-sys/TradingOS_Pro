import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

ROOT = "/mnt/e/Trading/nse_stock_data_adj"

DB = {
    "host": "/var/run/postgresql",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres"
}

BATCH_SIZE = 5000


def get_conn():
    return psycopg2.connect(**DB)


def to_num(x):
    return pd.to_numeric(x, errors="coerce")


def normalize(df, path):

    cols = {
        c.upper().replace(" ", "").strip(): c
        for c in df.columns
    }

    def col(*names):

        for n in names:

            key = n.upper().replace(" ", "").strip()

            if key in cols:
                return cols[key]

        return None

    date_c = col("DATE")
    open_c = col("OPEN")
    high_c = col("HIGH")
    low_c = col("LOW")
    close_c = col("CLOSE")
    adj_c = col("ADJ CLOSE", "ADJCLOSE")
    vol_c = col("VOLUME")

    symbol = os.path.basename(path)
    symbol = symbol.replace("_history.csv", "")
    symbol = symbol.replace(".csv", "")
    symbol = symbol.strip().upper()

    out = pd.DataFrame()

    out["symbol"] = [symbol] * len(df)

    out["trade_date"] = pd.to_datetime(
        df[date_c],
        errors="coerce"
    ).dt.date

    out["open"] = to_num(df[open_c]) if open_c else None
    out["high"] = to_num(df[high_c]) if high_c else None
    out["low"] = to_num(df[low_c]) if low_c else None
    out["close"] = to_num(df[close_c]) if close_c else None

    out["adj_close"] = (
        to_num(df[adj_c])
        if adj_c else out["close"]
    )

    out["volume"] = (
        to_num(df[vol_c]).fillna(0).astype("int64")
        if vol_c else 0
    )

    out["source_file"] = os.path.basename(path)

    out = out.dropna(
        subset=["trade_date", "adj_close"]
    )

    return out


def insert_df(df):

    if df.empty:
        return 0

    rows = list(df[[
        "symbol",
        "trade_date",
        "open",
        "high",
        "low",
        "close",
        "adj_close",
        "volume",
        "source_file"
    ]].itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.equity_adj_eod (

        symbol,
        trade_date,

        open,
        high,
        low,
        close,

        adj_close,

        volume,

        source_file

    )
    VALUES (
        %s,%s,
        %s,%s,%s,%s,
        %s,
        %s,
        %s
    )
    ON CONFLICT (symbol, trade_date)
    DO NOTHING
    """

    with get_conn() as conn:

        with conn.cursor() as cur:

            execute_batch(
                cur,
                sql,
                rows,
                page_size=BATCH_SIZE
            )

        conn.commit()

    return len(rows)


def process_file(path):

    try:

        print(f"\nProcessing: {path}")

        df = pd.read_csv(path)

        norm = normalize(df, path)

        inserted = insert_df(norm)

        print(f"Inserted: {inserted}")

        return inserted

    except Exception as e:

        print(f"FAILED: {path}")
        print(e)

        return 0


def main():

    files = glob.glob(
        ROOT + "/**/*.csv",
        recursive=True
    )

    print(f"TOTAL FILES: {len(files)}")

    total = 0

    for f in sorted(files):

        total += process_file(f)

    print("\nDONE")
    print("TOTAL INSERTED:", total)


if __name__ == "__main__":
    main()
