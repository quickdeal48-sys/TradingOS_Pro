import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

# =========================================================
# CONFIG
# =========================================================

BASE_DIR = "/mnt/e/Trading/TradingOS_Pro/eod_vwap"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TABLE = "public.eod_vwap_delivery"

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

print(f"📂 VWAP files found: {len(files)}")

total_rows = 0
success_files = 0
failed_files = 0

# =========================================================
# PROCESS FILES
# =========================================================

for i, file in enumerate(files, start=1):

    try:

        symbol = os.path.basename(file).replace(".csv", "")

        print(f"\n📥 [{i}/{len(files)}] {symbol}")

        # =================================================
        # READ CSV
        # =================================================

        df = pd.read_csv(file)

        # =================================================
        # CLEAN COLUMN NAMES
        # =================================================

        df.columns = [
            c.strip()
             .upper()
             .replace(" ", "_")
             .replace("%", "PCT_")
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
        # CLEAN NUMERIC COLUMNS
        # =================================================

        numeric_cols = [
            "PREV_CLOSE",
            "OPEN",
            "HIGH",
            "LOW",
            "LAST",
            "CLOSE",
            "VWAP",
            "VOLUME",
            "TURNOVER",
            "TRADES",
            "DELIVERABLE_VOLUME",
            "PCT_DELIVERBLE"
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
                symbol,

                r.DATE,

                getattr(r, "SERIES", None),

                float(r.PREV_CLOSE) if pd.notna(r.PREV_CLOSE) else None,

                float(r.OPEN) if pd.notna(r.OPEN) else None,
                float(r.HIGH) if pd.notna(r.HIGH) else None,
                float(r.LOW) if pd.notna(r.LOW) else None,

                float(r.LAST) if pd.notna(r.LAST) else None,
                float(r.CLOSE) if pd.notna(r.CLOSE) else None,

                float(r.VWAP) if pd.notna(r.VWAP) else None,

                float(r.VOLUME) if pd.notna(r.VOLUME) else None,

                float(r.TURNOVER) if pd.notna(r.TURNOVER) else None,

                float(r.TRADES) if pd.notna(r.TRADES) else None,

                float(r.DELIVERABLE_VOLUME)
                if pd.notna(r.DELIVERABLE_VOLUME)
                else None,

                float(r.PCT_DELIVERBLE)
                if pd.notna(r.PCT_DELIVERBLE)
                else None
            ))

        # =================================================
        # INSERT
        # =================================================

        sql = f"""
        INSERT INTO {TABLE} (

            symbol,
            trade_date,

            series,

            prev_close,

            open,
            high,
            low,

            last,
            close,

            vwap,

            volume,

            turnover,

            trades,

            deliverable_volume,

            pct_deliverable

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

print(f"\n🎯 TOTAL VWAP ROWS LOADED: {total_rows:,}")

print("=" * 60)
