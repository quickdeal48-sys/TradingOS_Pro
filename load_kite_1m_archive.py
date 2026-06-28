import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

BASE_DIR = "/mnt/e/Trading/TradingOS_Pro/kite_1m__DATE"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TARGET_TABLE = "public.ohlc_intraday"
LOG_TABLE = "data_ops.kite_1m_load_log"

BATCH_SIZE = 5000

conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = sorted(
    glob.glob(os.path.join(BASE_DIR, "**", "*.csv"), recursive=True)
)

print(f"📂 Kite 1m files found: {len(files):,}")

total_attempted = 0
total_inserted = 0
success_files = 0
failed_files = 0
skipped_files = 0

for i, file in enumerate(files, start=1):

    symbol = os.path.basename(os.path.dirname(file)).strip().upper()

    try:
        # Skip already successful files
        cur.execute(
            f"""
            SELECT 1
            FROM {LOG_TABLE}
            WHERE source_file = %s
              AND status = 'SUCCESS'
            LIMIT 1
            """,
            (file,)
        )

        if cur.fetchone():
            skipped_files += 1
            continue

        print(f"\n📥 [{i}/{len(files)}] {symbol} | {os.path.basename(file)}")

        df = pd.read_csv(file)

        df.columns = [c.strip().lower() for c in df.columns]

        required = ["date", "open", "high", "low", "close", "volume"]
        missing = [c for c in required if c not in df.columns]

        if missing:
            raise Exception(f"Missing columns: {missing}")

        # Parse timezone-aware Kite timestamp, convert to IST naive timestamp
        df["ts"] = pd.to_datetime(df["date"], errors="coerce", utc=True)
        df["ts"] = df["ts"].dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)

        for col in ["open", "high", "low", "close", "volume"]:
            df[col] = pd.to_numeric(df[col], errors="coerce")

        df = df.dropna(subset=["ts", "open", "high", "low", "close"])
        df = df.drop_duplicates(subset=["ts"])

        rows = [
            (
                "NSE",
                symbol,
                "1m",
                r.ts,
                float(r.open),
                float(r.high),
                float(r.low),
                float(r.close),
                int(r.volume) if pd.notna(r.volume) else None,
                None,
                None,
                0,
            )
            for r in df.itertuples(index=False)
        ]

        if not rows:
            inserted_count = 0
        else:
            sql = f"""
            INSERT INTO {TARGET_TABLE} (
                exchange,
                symbol,
                interval,
                ts,
                open,
                high,
                low,
                close,
                volume,
                trades,
                vwap,
                oi
            )
            VALUES %s
            ON CONFLICT DO NOTHING
            RETURNING 1
            """

            result = execute_values(
                cur,
                sql,
                rows,
                page_size=BATCH_SIZE,
                fetch=True
            )

            inserted_count = len(result)

        cur.execute(
            f"""
            INSERT INTO {LOG_TABLE} (
                source_file,
                symbol,
                attempted_rows,
                inserted_rows,
                status,
                error_text
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (source_file)
            DO UPDATE SET
                attempted_rows = EXCLUDED.attempted_rows,
                inserted_rows = EXCLUDED.inserted_rows,
                status = EXCLUDED.status,
                error_text = EXCLUDED.error_text,
                loaded_at = NOW()
            """,
            (
                file,
                symbol,
                len(rows),
                inserted_count,
                "SUCCESS",
                None,
            )
        )

        conn.commit()

        total_attempted += len(rows)
        total_inserted += inserted_count
        success_files += 1

        print(f"✅ Attempted: {len(rows):,} | Inserted new: {inserted_count:,}")

    except KeyboardInterrupt:
        conn.rollback()
        print("\n🛑 Stopped manually")
        break

    except Exception as e:
        conn.rollback()
        failed_files += 1

        cur.execute(
            f"""
            INSERT INTO {LOG_TABLE} (
                source_file,
                symbol,
                attempted_rows,
                inserted_rows,
                status,
                error_text
            )
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (source_file)
            DO UPDATE SET
                status = EXCLUDED.status,
                error_text = EXCLUDED.error_text,
                loaded_at = NOW()
            """,
            (
                file,
                symbol,
                0,
                0,
                "FAILED",
                str(e),
            )
        )

        conn.commit()

        print(f"❌ Error: {e}")

cur.close()
conn.close()

print("\n" + "=" * 70)
print(f"✅ Success files : {success_files:,}")
print(f"⏭️ Skipped files : {skipped_files:,}")
print(f"❌ Failed files  : {failed_files:,}")
print(f"📊 Attempted rows: {total_attempted:,}")
print(f"🎯 Inserted rows : {total_inserted:,}")
print("=" * 70)
