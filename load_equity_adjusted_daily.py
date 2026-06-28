import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

BASE_DIR = "/mnt/e/Trading/TradingOS_Pro/nse_stock_data_adj"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TABLE = "public.equity_adjusted_daily"

conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = glob.glob(os.path.join(BASE_DIR, "*_history.csv"))

files = sorted(files)

print(f"📂 Adjusted history files found: {len(files)}")

total_rows = 0

for i, file in enumerate(files, start=1):

    try:

        symbol = os.path.basename(file).replace("_history.csv", "")

        print(f"\n📥 [{i}/{len(files)}] {symbol}")

        df = pd.read_csv(file)

        df.columns = [c.strip().upper().replace(" ", "_") for c in df.columns]

        df["DATE"] = pd.to_datetime(
            df["DATE"],
            errors="coerce"
        ).dt.date

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                symbol,

                r.DATE,

                r.OPEN,
                r.HIGH,
                r.LOW,
                r.CLOSE,

                r.ADJ_CLOSE,

                r.VOLUME
            ))

        sql = f"""
        INSERT INTO {TABLE} (
            symbol,
            trade_date,
            open,
            high,
            low,
            close,
            adj_close,
            volume
        )
        VALUES %s
        ON CONFLICT DO NOTHING
        """

        execute_values(
            cur,
            sql,
            rows,
            page_size=5000
        )

        conn.commit()

        total_rows += len(rows)

        print(f"✅ Loaded rows: {len(rows):,}")

    except Exception as e:

        conn.rollback()

        print(f"❌ Error: {e}")

cur.close()
conn.close()

print(f"\n🎯 TOTAL ADJUSTED DAILY ROWS LOADED: {total_rows:,}")
