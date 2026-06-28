import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

BASE_DIR = "/mnt/e/ATUL+srn+book"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

files = sorted(
    glob.glob(BASE_DIR + "/**/sec_bhavdata_full_*.csv", recursive=True)
)

print("Files:", len(files))

sql = """
INSERT INTO research.nse_delivery_recent
(
    symbol,
    series,
    trade_date,
    ttl_trd_qnty,
    deliv_qty,
    deliv_per,
    source_file
)
VALUES %s
ON CONFLICT (symbol, trade_date)
DO UPDATE SET
    series = EXCLUDED.series,
    ttl_trd_qnty = EXCLUDED.ttl_trd_qnty,
    deliv_qty = EXCLUDED.deliv_qty,
    deliv_per = EXCLUDED.deliv_per,
    source_file = EXCLUDED.source_file;
"""

def num(x):
    return pd.to_numeric(x, errors="coerce")

conn = psycopg2.connect(**DB)
cur = conn.cursor()

total = 0

for i, f in enumerate(files, 1):
    try:
        df = pd.read_csv(f)
        df.columns = [c.strip().upper() for c in df.columns]

        df = df[df["SERIES"].astype(str).str.strip().eq("EQ")].copy()

        if df.empty:
            continue

        df["TRADE_DATE"] = pd.to_datetime(
            df["DATE1"],
            errors="coerce"
        ).dt.date

        df["TTL_TRD_QNTY"] = num(df["TTL_TRD_QNTY"])
        df["DELIV_QTY"] = num(df["DELIV_QTY"])
        df["DELIV_PER"] = num(df["DELIV_PER"])

        df = df.dropna(subset=["SYMBOL", "TRADE_DATE"])

        rows = []

        for r in df.itertuples(index=False):
            deliv_per = None if pd.isna(r.DELIV_PER) else float(r.DELIV_PER) / 100.0

            rows.append((
                str(r.SYMBOL).strip(),
                str(r.SERIES).strip(),
                r.TRADE_DATE,
                None if pd.isna(r.TTL_TRD_QNTY) else int(r.TTL_TRD_QNTY),
                None if pd.isna(r.DELIV_QTY) else int(r.DELIV_QTY),
                deliv_per,
                os.path.basename(f),
            ))

        if rows:
            execute_values(cur, sql, rows, page_size=5000)
            conn.commit()
            total += len(rows)

        print(f"{i}/{len(files)} loaded | rows={total:,} | {os.path.basename(f)}")

    except Exception as e:
        conn.rollback()
        print("FAILED:", f)
        print(e)

cur.close()
conn.close()

print("DONE rows:", total)

