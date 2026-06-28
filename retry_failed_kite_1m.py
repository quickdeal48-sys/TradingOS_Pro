import os
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TARGET_TABLE = "public.ohlc_intraday"
LOG_TABLE = "data_ops.kite_1m_load_log"

BIGINT_MAX = 9223372036854775807

conn = psycopg2.connect(**DB)
cur = conn.cursor()

cur.execute(f"""
    SELECT source_file
    FROM {LOG_TABLE}
    WHERE status = 'FAILED'
    ORDER BY source_file
""")

files = [r[0] for r in cur.fetchall()]

print(f"🔁 Failed files to retry: {len(files)}")

success = 0
failed = 0
total_inserted = 0

for i, file in enumerate(files, start=1):

    symbol = os.path.basename(
        os.path.dirname(file)
    ).strip().upper()

    try:
        print(
            f"\n📥 Retry [{i}/{len(files)}] "
            f"{symbol} | {os.path.basename(file)}"
        )

        df = pd.read_csv(file)

        # normalize column names
        df.columns = [
            c.strip().lower()
            for c in df.columns
        ]

        # =========================================================
        # HANDLE ALTERNATE TIMESTAMP COLUMN NAMES
        # =========================================================

        if "date" not in df.columns:

            # Some files already use ts
            if "ts" in df.columns:
                df = df.rename(
                    columns={"ts": "date"}
                )

            else:
                possible_date_cols = [
                    "datetime",
                    "timestamp",
                    "time",
                    "index",
                    "unnamed: 0"
                ]

                found = None

                for c in possible_date_cols:
                    if c in df.columns:
                        found = c
                        break

                if found:
                    df = df.rename(
                        columns={found: "date"}
                    )

                else:
                    raise Exception(
                        f"No usable date column. "
                        f"Columns={list(df.columns)}"
                    )

        # =========================================================
        # REQUIRED PRICE COLUMNS
        # =========================================================

        required_price_cols = [
            "open",
            "high",
            "low",
            "close"
        ]

        for col in required_price_cols:
            if col not in df.columns:
                raise Exception(
                    f"Missing price column: {col}"
                )

        # volume optional
        if "volume" not in df.columns:
            df["volume"] = None

        # =========================================================
        # TIMESTAMP NORMALIZATION
        # =========================================================

        df["ts"] = pd.to_datetime(
            df["date"],
            errors="coerce",
            utc=True
        )

        df["ts"] = (
            df["ts"]
            .dt.tz_convert("Asia/Kolkata")
            .dt.tz_localize(None)
        )

        # =========================================================
        # NUMERIC CLEANING
        # =========================================================

        for col in [
            "open",
            "high",
            "low",
            "close",
            "volume"
        ]:
            df[col] = pd.to_numeric(
                df[col],
                errors="coerce"
            )

        # remove bad rows
        df = df.dropna(
            subset=[
                "ts",
                "open",
                "high",
                "low",
                "close"
            ]
        )

        # remove duplicate timestamps
        df = df.drop_duplicates(
            subset=["ts"]
        )

        # =========================================================
        # BUILD INSERT ROWS
        # =========================================================

        rows = []

        for r in df.itertuples(index=False):

            vol = None

            if pd.notna(r.volume):
                try:
                    v = int(r.volume)

                    if 0 <= v <= BIGINT_MAX:
                        vol = v

                except Exception:
                    vol = None

            rows.append((
                "NSE",                 # exchange
                symbol,                # symbol
                "1m",                  # interval
                r.ts,                  # ts
                float(r.open),         # open
                float(r.high),         # high
                float(r.low),          # low
                float(r.close),        # close
                vol,                   # volume
                None,                  # trades
                None,                  # vwap
                0                      # oi
            ))

        # =========================================================
        # INSERT
        # =========================================================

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

        inserted = 0

        if rows:

            result = execute_values(
                cur,
                sql,
                rows,
                page_size=5000,
                fetch=True
            )

            inserted = len(result)

        # =========================================================
        # UPDATE LOAD LOG
        # =========================================================

        cur.execute(f"""
            UPDATE {LOG_TABLE}
            SET
                attempted_rows = %s,
                inserted_rows = %s,
                status = 'SUCCESS_RETRY',
                error_text = NULL,
                loaded_at = NOW()
            WHERE source_file = %s
        """, (
            len(rows),
            inserted,
            file
        ))

        conn.commit()

        success += 1
        total_inserted += inserted

        print(
            f"✅ Retry success | "
            f"attempted={len(rows):,} "
            f"inserted={inserted:,}"
        )

    except Exception as e:

        conn.rollback()

        failed += 1

        print(f"❌ Retry failed: {e}")

# =========================================================
# CLOSE
# =========================================================

cur.close()
conn.close()

print("\n" + "=" * 70)

print(f"✅ Retry success files : {success}")
print(f"❌ Retry failed files  : {failed}")
print(f"🎯 Retry inserted rows : {total_inserted:,}")

print("=" * 70)
