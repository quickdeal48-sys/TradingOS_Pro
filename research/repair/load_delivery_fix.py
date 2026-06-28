import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

ROOT = "/mnt/e/Trading/EOD VWAP"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = sorted(glob.glob(ROOT + "/*.csv"))
print("Files:", len(files))

sql = """
INSERT INTO research.equity_delivery_fix
(symbol, trade_date, deliverable_qty, deliverable_pct)
VALUES %s
ON CONFLICT (symbol, trade_date)
DO UPDATE SET
    deliverable_qty = EXCLUDED.deliverable_qty,
    deliverable_pct = EXCLUDED.deliverable_pct
"""

total = 0

for i, f in enumerate(files, 1):
    df = pd.read_csv(f)
    df.columns = [c.strip() for c in df.columns]

    required = ["Date", "Symbol", "Deliverable Volume", "%Deliverble"]
    if any(c not in df.columns for c in required):
        print("Missing columns:", os.path.basename(f))
        continue

    df["trade_date"] = pd.to_datetime(df["Date"], errors="coerce").dt.date
    df["deliverable_qty"] = pd.to_numeric(df["Deliverable Volume"], errors="coerce")
    df["deliverable_pct"] = pd.to_numeric(df["%Deliverble"], errors="coerce")

    df = df.dropna(subset=["Symbol", "trade_date"])

    df = df.drop_duplicates(
        subset=["Symbol", "trade_date"],
        keep="last"
    )
    dups = df.duplicated(
        subset=["Symbol", "trade_date"],
        keep=False
    )

    if dups.any():
        print("\nDUPLICATES FOUND:", os.path.basename(f))
        print(
            df.loc[
                dups,
                ["Symbol", "trade_date"]
            ].head(20)
        )

    rows = []
    for r in df.itertuples(index=False):
        rows.append((
            str(r.Symbol).strip(),
            r.trade_date,
            None if pd.isna(r.deliverable_qty) else int(r.deliverable_qty),
            None if pd.isna(r.deliverable_pct) else float(r.deliverable_pct),
        ))

    if rows:
        execute_values(cur, sql, rows, page_size=5000)
        conn.commit()
        total += len(rows)

    if i % 100 == 0:
        print(f"{i}/{len(files)} files | rows={total:,}")

cur.close()
conn.close()
print("DONE rows:", total)
