import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

# =========================================================
# CONFIG
# =========================================================

BASE_DIR = "/mnt/e/Trading/TradingOS_Pro/index"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TABLE = "public.index_daily"

# =========================================================
# DB CONNECT
# =========================================================

conn = psycopg2.connect(**DB)
cur = conn.cursor()

# =========================================================
# FILE LIST
# =========================================================

files = glob.glob(os.path.join(BASE_DIR, "*.csv"))

files = sorted(files)

print(f"📂 Index files found: {len(files)}")

total_rows = 0
success_files = 0
failed_files = 0

# =========================================================
# PROCESS FILES
# =========================================================

for i, file in enumerate(files, start=1):

    try:

        index_name = os.path.basename(file).replace(".csv", "")

        print(f"\n📥 [{i}/{len(files)}] {index_name}")

        # =================================================
        # READ CSV
        # =================================================

        df = pd.read_csv(file)

        # =================================================
        # CLEAN COLUMNS
        # =================================================

        df.columns = [
            c.strip().upper().replace(" ", "_")
            for c in df.columns
        ]

        # =================================================
        # DATE PARSE
        # =================================================

        df["DATE"] = pd.to_datetime(
            df["DATE"],
            errors="coerce"
        ).dt.date

        # =================================================
        # NUMERIC CLEAN
        # =================================================

        numeric_cols = [
            "OPEN",
            "HIGH",
            "LOW",
            "CLOSE",
            "VOLUME",
            "TURNOVER"
        ]

        for col in numeric_cols:

            if col in df.columns:

                df[col] = pd.to_numeric(
                    df[col],
                    errors="coerce"
                )

        # =================================================
        # DROP BAD ROWS
        # =================================================

        df = df.dropna(subset=["DATE"])

        # =================================================
        # BUILD ROWS
        # =================================================

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                index_name,

                r.DATE,

                float(r.OPEN) if pd.notna(r.OPEN) else None,
                float(r.HIGH) if pd.notna(r.HIGH) else None,
                float(r.LOW) if pd.notna(r.LOW) else None,
                float(r.CLOSE) if pd.notna(r.CLOSE) else None,

                float(r.VOLUME) if pd.notna(r.VOLUME) else None,

                float(r.TURNOVER) if pd.notna(r.TURNOVER) else None
            ))

        # =================================================
        # INSERT
        # =================================================

        sql = f"""
        INSERT INTO {TABLE} (

            index_name,
            trade_date,

            open,
            high,
            low,
            close,

            volume,

            turnover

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
        success_files += 1

        print(f"✅ Loaded rows: {len(rows):,}")

    except Exception as e:

        conn.rollback()

        failed_files += 1

        print(f"❌ Error loading {file}")
        print(f"❌ {e}")

# =========================================================
# CLOSE
# =========================================================

cur.close()
conn.close()

# =========================================================
# FINAL SUMMARY
# =========================================================

print("\n" + "=" * 60)

print(f"✅ SUCCESS FILES : {success_files}")
print(f"❌ FAILED FILES  : {failed_files}")

print(f"\n🎯 TOTAL INDEX ROWS LOADED: {total_rows:,}")

print("=" * 60)
