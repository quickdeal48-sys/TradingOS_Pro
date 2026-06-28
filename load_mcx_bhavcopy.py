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

TABLE = "public.mcx_eod"

conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = glob.glob(
    os.path.join(BASE_DIR, "**", "*_MCX.csv"),
    recursive=True
)

files += glob.glob(
    os.path.join(BASE_DIR, "*_MCX.csv")
)

files = sorted(list(set(files)))

print(f"📂 MCX files found: {len(files)}")

total_rows = 0

for i, file in enumerate(files, start=1):

    try:

        print(f"\n📥 [{i}/{len(files)}] {os.path.basename(file)}")

        df = pd.read_csv(file)

        df.columns = [c.strip().upper() for c in df.columns]

        df["DATE"] = pd.to_datetime(
            df["DATE"],
            format="%d %b %Y",
            errors="coerce"
        ).dt.date

        df["EXPIRY_DATE"] = pd.to_datetime(
            df["EXPIRY_DATE"],
            format="%d %b %Y",
            errors="coerce"
        ).dt.date

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                str(r.INSTRUMENTNAME).strip(),
                str(r.SYMBOL).strip(),

                r.EXPIRY_DATE,

                str(r.OPTIONTYPE).strip(),
                r.STRIKEPRICE,

                r.DATE,

                r.OPEN,
                r.HIGH,
                r.LOW,
                r.CLOSE,

                r.PREVIOUS_CLOSE,

                r.VOLUME_IN_LOTS,
                str(r.VOLUME_IN_000_S).strip(),

                r.VALUE_IN_LAKHS,

                r.OPEN_INTEREST_IN_LOTS,
            ))

        sql = f"""
        INSERT INTO {TABLE} (
            instrument_name,
            symbol,
            expiry_date,
            option_type,
            strike_price,
            trade_date,
            open,
            high,
            low,
            close,
            previous_close,
            volume_in_lots,
            volume_text,
            value_in_lakhs,
            open_interest_in_lots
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

print(f"\n🎯 TOTAL MCX ROWS LOADED: {total_rows:,}")
