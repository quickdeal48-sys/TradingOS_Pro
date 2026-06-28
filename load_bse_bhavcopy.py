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

TABLE = "public.bse_cash_eod"

conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = glob.glob(
    os.path.join(BASE_DIR, "**", "*_BSE.csv"),
    recursive=True
)

files += glob.glob(
    os.path.join(BASE_DIR, "*_BSE.csv")
)

files = sorted(list(set(files)))

print(f"📂 BSE files found: {len(files)}")

total_rows = 0

for i, file in enumerate(files, start=1):

    try:

        print(f"\n📥 [{i}/{len(files)}] {os.path.basename(file)}")

        df = pd.read_csv(file)

        df.columns = [c.strip().upper() for c in df.columns]

        # Extract date from filename
        basename = os.path.basename(file)

        trade_date = pd.to_datetime(
            basename[:8],
            format="%Y%m%d",
            errors="coerce"
        ).date()

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                r.SC_CODE,
                str(r.SC_NAME).strip(),

                str(r.SC_GROUP).strip(),
                str(r.SC_TYPE).strip(),

                trade_date,

                r.OPEN,
                r.HIGH,
                r.LOW,
                r.CLOSE,

                r.LAST,
                r.PREVCLOSE,

                r.NO_TRADES,
                r.NO_OF_SHRS,

                r.NET_TURNOV,

                str(r.TDCLOINDI).strip(),
            ))

        sql = f"""
        INSERT INTO {TABLE} (
            sc_code,
            sc_name,
            sc_group,
            sc_type,
            trade_date,
            open,
            high,
            low,
            close,
            last,
            prevclose,
            no_trades,
            no_of_shrs,
            net_turnov,
            tdcloindi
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

print(f"\n🎯 TOTAL BSE ROWS LOADED: {total_rows:,}")
