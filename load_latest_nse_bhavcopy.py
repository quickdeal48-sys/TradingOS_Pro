import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

BASE_DIR = "/mnt/e/Trading/TradingOS_Pro/Samco_Extracted/csv"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TABLE = "public.nse_cash_eod"

conn = psycopg2.connect(**DB)
cur = conn.cursor()

# ONLY root-level NSE files
files = glob.glob(
    os.path.join(BASE_DIR, "*_NSE.csv")
)

files = sorted(files)

print(f"📂 Root NSE files found: {len(files)}")

total_rows = 0

for i, file in enumerate(files, start=1):

    try:

        print(f"\n📥 [{i}/{len(files)}] {os.path.basename(file)}")

        df = pd.read_csv(file)

        df.columns = [c.strip().upper() for c in df.columns]

        required = [
            "SYMBOL",
            "SERIES",
            "OPEN",
            "HIGH",
            "LOW",
            "CLOSE",
            "LAST",
            "PREVCLOSE",
            "TOTTRDQTY",
            "TOTTRDVAL",
            "TIMESTAMP",
            "TOTALTRADES",
            "ISIN",
        ]

        missing = [c for c in required if c not in df.columns]

        if missing:
            print(f"⚠️ Missing columns: {missing}")
            continue

        df["trade_date"] = pd.to_datetime(
            df["TIMESTAMP"],
            format="%d-%b-%Y",
            errors="coerce"
        ).dt.date

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                str(r.SYMBOL).strip(),
                str(r.SERIES).strip(),
                str(r.ISIN).strip(),

                r.trade_date,

                r.OPEN,
                r.HIGH,
                r.LOW,
                r.CLOSE,

                r.LAST,
                r.PREVCLOSE,

                int(r.TOTTRDQTY) if pd.notnull(r.TOTTRDQTY) else None,
                float(r.TOTTRDVAL) if pd.notnull(r.TOTTRDVAL) else None,
                int(r.TOTALTRADES) if pd.notnull(r.TOTALTRADES) else None,
            ))

        sql = f"""
        INSERT INTO {TABLE} (
            symbol,
            series,
            isin,
            trade_date,
            open,
            high,
            low,
            close,
            last,
            prevclose,
            volume,
            turnover,
            total_trades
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

print(f"\n🎯 TOTAL ROOT FILE ROWS LOADED: {total_rows:,}")
