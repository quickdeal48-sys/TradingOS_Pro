import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

BASE_DIR = "/mnt/e/ATUL+srn+book/nse-sec-bhavdata-full-master/nse-sec-bhavdata-full-master"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

files = sorted(glob.glob(BASE_DIR + "/**/*.csv", recursive=True))
print("Files:", len(files))

sql = """
INSERT INTO research.nse_delivery_eod
(
    symbol, series, trade_date,
    prev_close, open_price, high_price, low_price, last_price, close_price, avg_price,
    volume, turnover_lacs, no_of_trades,
    deliv_qty, deliv_per, source_file
)
VALUES %s
ON CONFLICT (symbol, trade_date)
DO UPDATE SET
    series = EXCLUDED.series,
    prev_close = EXCLUDED.prev_close,
    open_price = EXCLUDED.open_price,
    high_price = EXCLUDED.high_price,
    low_price = EXCLUDED.low_price,
    last_price = EXCLUDED.last_price,
    close_price = EXCLUDED.close_price,
    avg_price = EXCLUDED.avg_price,
    volume = EXCLUDED.volume,
    turnover_lacs = EXCLUDED.turnover_lacs,
    no_of_trades = EXCLUDED.no_of_trades,
    deliv_qty = EXCLUDED.deliv_qty,
    deliv_per = EXCLUDED.deliv_per,
    source_file = EXCLUDED.source_file;
"""

def clean_columns(df):
    df.columns = [c.strip().upper() for c in df.columns]
    return df

def n(x):
    return pd.to_numeric(x, errors="coerce")

conn = psycopg2.connect(**DB)
cur = conn.cursor()

total = 0

for i, f in enumerate(files, 1):
    try:
        df = pd.read_csv(f)
        df = clean_columns(df)

        required = [
            "SYMBOL", "SERIES", "DATE1",
            "PREV_CLOSE", "OPEN_PRICE", "HIGH_PRICE", "LOW_PRICE",
            "LAST_PRICE", "CLOSE_PRICE", "AVG_PRICE",
            "TTL_TRD_QNTY", "TURNOVER_LACS", "NO_OF_TRADES",
            "DELIV_QTY", "DELIV_PER"
        ]

        missing = [c for c in required if c not in df.columns]
        if missing:
            print("SKIP missing columns:", os.path.basename(f), missing)
            continue

        df = df[df["SERIES"].astype(str).str.strip().eq("EQ")].copy()

        if df.empty:
            continue

        df["TRADE_DATE"] = pd.to_datetime(
            df["DATE1"].astype(str).str.strip(),
            format="%d-%b-%Y",
            errors="coerce"
        ).dt.date

        for col in [
            "PREV_CLOSE", "OPEN_PRICE", "HIGH_PRICE", "LOW_PRICE",
            "LAST_PRICE", "CLOSE_PRICE", "AVG_PRICE",
            "TTL_TRD_QNTY", "TURNOVER_LACS", "NO_OF_TRADES",
            "DELIV_QTY", "DELIV_PER"
        ]:
            df[col] = n(df[col])

        df = df.dropna(subset=["SYMBOL", "TRADE_DATE"])

        rows = []
        for r in df.itertuples(index=False):
            rows.append((
                str(r.SYMBOL).strip(),
                str(r.SERIES).strip(),
                r.TRADE_DATE,

                None if pd.isna(r.PREV_CLOSE) else float(r.PREV_CLOSE),
                None if pd.isna(r.OPEN_PRICE) else float(r.OPEN_PRICE),
                None if pd.isna(r.HIGH_PRICE) else float(r.HIGH_PRICE),
                None if pd.isna(r.LOW_PRICE) else float(r.LOW_PRICE),
                None if pd.isna(r.LAST_PRICE) else float(r.LAST_PRICE),
                None if pd.isna(r.CLOSE_PRICE) else float(r.CLOSE_PRICE),
                None if pd.isna(r.AVG_PRICE) else float(r.AVG_PRICE),

                None if pd.isna(r.TTL_TRD_QNTY) else int(r.TTL_TRD_QNTY),
                None if pd.isna(r.TURNOVER_LACS) else float(r.TURNOVER_LACS),
                None if pd.isna(r.NO_OF_TRADES) else int(r.NO_OF_TRADES),

                None if pd.isna(r.DELIV_QTY) else int(r.DELIV_QTY),
                None if pd.isna(r.DELIV_PER) else float(r.DELIV_PER) / 100.0,
                os.path.basename(f),
            ))

        if rows:
            execute_values(cur, sql, rows, page_size=5000)
            conn.commit()
            total += len(rows)

        if i % 100 == 0:
            print(f"{i}/{len(files)} files | rows={total:,}")

    except Exception as e:
        conn.rollback()
        print("FAILED:", f, e)

cur.close()
conn.close()

print("DONE rows:", total)
