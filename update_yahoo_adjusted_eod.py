import pandas as pd
import yfinance as yf
import psycopg2
from psycopg2.extras import execute_batch
from datetime import datetime, timedelta

DB = {
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
    "host": "127.0.0.1",
    "port": 5433
}

BATCH_SIZE = 1000

START_DATE = "2024-06-12"

TODAY = (
    datetime.now() - timedelta(days=1)
).strftime("%Y-%m-%d")


def get_symbols():

    conn = psycopg2.connect(**DB)

    q = """
    SELECT symbol
    FROM research.universe_master
    WHERE active = true
    ORDER BY symbol
    """

    df = pd.read_sql(q, conn)

    conn.close()

    return df["symbol"].dropna().tolist()


def insert_rows(df):

    if df.empty:
        return 0

    conn = psycopg2.connect(**DB)

    cur = conn.cursor()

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
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)

    ON CONFLICT(symbol, trade_date)
    DO UPDATE SET
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        adj_close = EXCLUDED.adj_close,
        volume = EXCLUDED.volume;
    """

    execute_batch(
        cur,
        sql,
        rows,
        page_size=BATCH_SIZE
    )

    conn.commit()

    cur.close()
    conn.close()

    return len(rows)


def process_symbol(symbol):

    try:

        yf_symbol = f"{symbol}.NS"

        print(f"\nFETCHING: {yf_symbol}")

        df = yf.download(
            yf_symbol,
            start=START_DATE,
            end=TODAY,
            auto_adjust=False,
            progress=False
        )

        if df.empty:
            print("NO DATA")
            return 0

        df = df.reset_index()

        df.columns = [
            c[0] if isinstance(c, tuple) else c
            for c in df.columns
        ]

        print("COLUMNS:", df.columns.tolist())

        cols = {
            str(c).strip().lower(): c
            for c in df.columns
        }

        df2 = pd.DataFrame()

        df2["symbol"] = symbol

        date_col = None

        possible_dates = [
            "date",
            "datetime",
            "index"
        ]

        for p in possible_dates:

            if p in cols:
                date_col = cols[p]
                break

        if date_col is None:

            if len(df.columns) > 0:
                date_col = df.columns[0]

        if date_col is None:
            print("NO DATE COLUMN")
            return 0

        df2["trade_date"] = pd.to_datetime(
            df[date_col],
            errors="coerce"
        ).dt.date

        df2["open"] = pd.to_numeric(
            df[cols["open"]],
            errors="coerce"
        )

        df2["high"] = pd.to_numeric(
            df[cols["high"]],
            errors="coerce"
        )

        df2["low"] = pd.to_numeric(
            df[cols["low"]],
            errors="coerce"
        )

        df2["close"] = pd.to_numeric(
            df[cols["close"]],
            errors="coerce"
        )

        df2["adj_close"] = pd.to_numeric(
            df[cols["adj close"]],
            errors="coerce"
        )

        df2["volume"] = pd.to_numeric(
            df[cols["volume"]],
            errors="coerce"
        ).fillna(0).astype("int64")

        df2["source_file"] = "YAHOO_INCREMENTAL"

        df2 = df2.dropna(
            subset=[
                "trade_date",
                "open",
                "high",
                "low",
                "close",
                "adj_close"
            ]
        )

        inserted = insert_rows(df2)

        print(f"INSERTED: {inserted}")

        return inserted

    except Exception as e:

        print(f"FAILED: {symbol}")
        print(e)

        return 0


def main():

    symbols = get_symbols()

    print(f"\nTOTAL SYMBOLS: {len(symbols)}")

    total = 0

    for i, s in enumerate(symbols, 1):

        print(f"\n{i}/{len(symbols)}")

        total += process_symbol(s)

    print("\nDONE")
    print("TOTAL INSERTED:", total)


if __name__ == "__main__":
    main()
