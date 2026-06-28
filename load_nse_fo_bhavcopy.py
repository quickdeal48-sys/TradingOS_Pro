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

TABLE = "public.nse_fo_eod"

conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = glob.glob(
    os.path.join(BASE_DIR, "**", "*_NSEFO.csv"),
    recursive=True
)

files += glob.glob(
    os.path.join(BASE_DIR, "*_NSEFO.csv")
)

files = sorted(list(set(files)))

print(f"📂 NSEFO files found: {len(files)}")

total_rows = 0

for i, file in enumerate(files, start=1):

    try:

        print(f"\n📥 [{i}/{len(files)}] {os.path.basename(file)}")

        df = pd.read_csv(file)

        df.columns = [c.strip().upper() for c in df.columns]

        df["EXPIRY_DT_FINAL"] = pd.to_datetime(
            df["EXPIRY_DT_FINAL"],
            errors="coerce"
        ).dt.date

        df["TIMESTAMP"] = pd.to_datetime(
            df["TIMESTAMP"],
            format="%d-%b-%Y",
            errors="coerce"
        ).dt.date

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                str(r.INSTRUMENT).strip(),
                str(r.SYMBOL).strip(),

                r.EXPIRY_DT_FINAL,
                r.STRIKE_PR,
                str(r.OPTION_TYP).strip(),

                r.TIMESTAMP,

                r.OPEN,
                r.HIGH,
                r.LOW,
                r.CLOSE,
                r.SETTLE_PR,

                r.CONTRACTS,
                r.VAL_INLAKH,

                r.OPEN_INT,
                r.CHG_IN_OI,
            ))

        sql = f"""
        INSERT INTO {TABLE} (
            instrument,
            symbol,
            expiry_dt,
            strike_pr,
            option_typ,
            trade_date,
            open,
            high,
            low,
            close,
            settle_pr,
            contracts,
            val_inlakh,
            open_int,
            chg_in_oi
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

print(f"\n🎯 TOTAL NSEFO ROWS LOADED: {total_rows:,}")
