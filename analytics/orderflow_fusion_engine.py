# -*- coding: utf-8 -*-

import time
import logging
from logging.handlers import RotatingFileHandler

import psycopg2
import pandas as pd
from psycopg2.extras import execute_values


DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"

IMBALANCE_TABLE = "orderflow_signals_depth30"
ABSORPTION_TABLE = "absorption_signals_depth30"
SPOOF_TABLE = "spoof_signals_depth30"
STACKED_TABLE = "stacked_liquidity_signals_depth30"

OUT_TABLE = "orderflow_fusion_signals"

SLEEP_SECONDS = 1

LOG_FILE = "/mnt/e/Trading/Logs/orderflow_fusion_engine.log"

logger = logging.getLogger("ORDERFLOW_FUSION")
logger.setLevel(logging.INFO)

handler = RotatingFileHandler(LOG_FILE, maxBytes=20 * 1024 * 1024, backupCount=5)
handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

if not logger.handlers:
    logger.addHandler(handler)


def log(msg):
    print(msg)
    logger.info(msg)


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def setup_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.{OUT_TABLE} (
            instrument_key TEXT PRIMARY KEY,
            ts TIMESTAMP NOT NULL,
            ltp REAL,

            imbalance_score REAL,
            absorption_score REAL,
            spoof_score REAL,
            stacked_score REAL,

            final_score REAL,
            confidence REAL,

            bias TEXT,
            reason TEXT,

            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


def fetch_data():
    conn = get_conn()

    q = f"""
    SELECT
        i.instrument_key,
        i.ts,
        i.ltp,

        i.signal AS imbalance_signal,
        i.pressure_score,

        a.signal AS absorption_signal,
        a.score AS absorption_score_raw,

        s.signal AS spoof_signal,
        s.score AS spoof_score_raw,

        st.signal AS stacked_signal,
        st.score AS stacked_score_raw

    FROM {SCHEMA}.{IMBALANCE_TABLE} i
    LEFT JOIN {SCHEMA}.{ABSORPTION_TABLE} a
        ON i.instrument_key = a.instrument_key
    LEFT JOIN {SCHEMA}.{SPOOF_TABLE} s
        ON i.instrument_key = s.instrument_key
    LEFT JOIN {SCHEMA}.{STACKED_TABLE} st
        ON i.instrument_key = st.instrument_key
    """

    df = pd.read_sql(q, conn)
    conn.close()
    return df


def safe(x):
    if pd.isna(x):
        return 0.0
    return float(x)


def imbalance_component(signal, score):
    if signal == "STRONG_BUY_PRESSURE":
        return min(100, abs(score))

    if signal == "BUY_PRESSURE":
        return min(70, abs(score))

    if signal == "STRONG_SELL_PRESSURE":
        return -min(100, abs(score))

    if signal == "SELL_PRESSURE":
        return -min(70, abs(score))

    return 0.0


def absorption_component(signal, score):
    if signal == "BUY_ABSORPTION":
        return min(100, score)

    if signal == "SELL_ABSORPTION":
        return -min(100, score)

    return 0.0


def spoof_component(signal, score):
    # spoof interpretation:
    # bid removed = bearish
    # ask removed = bullish

    if signal == "SPOOF_ASK_REMOVED":
        return min(100, score)

    if signal == "SPOOF_BID_REMOVED":
        return -min(100, score)

    return 0.0


def stacked_component(signal, score):
    if signal == "STACKED_BID_SUPPORT":
        return min(100, score)

    if signal == "STACKED_ASK_RESISTANCE":
        return -min(100, score)

    return 0.0


def classify(final_score):
    if final_score >= 70:
        return "STRONG_LONG"

    if final_score >= 35:
        return "LONG_BIAS"

    if final_score <= -70:
        return "STRONG_SHORT"

    if final_score <= -35:
        return "SHORT_BIAS"

    return "NEUTRAL"


def build_reason(row):
    parts = []

    if row["imbalance_signal"]:
        parts.append(str(row["imbalance_signal"]))

    if row["absorption_signal"]:
        parts.append(str(row["absorption_signal"]))

    if row["spoof_signal"]:
        parts.append(str(row["spoof_signal"]))

    if row["stacked_signal"]:
        parts.append(str(row["stacked_signal"]))

    return " | ".join(parts)


def build_rows(df):
    rows = []

    for _, r in df.iterrows():
        imb = imbalance_component(
            r["imbalance_signal"],
            safe(r["pressure_score"])
        )

        absb = absorption_component(
            r["absorption_signal"],
            safe(r["absorption_score_raw"])
        )

        spoof = spoof_component(
            r["spoof_signal"],
            safe(r["spoof_score_raw"])
        )

        stacked = stacked_component(
            r["stacked_signal"],
            safe(r["stacked_score_raw"])
        )

        final_score = (
            imb * 0.30 +
            absb * 0.25 +
            spoof * 0.20 +
            stacked * 0.25
        )

        confidence = min(
            100.0,
            (
                abs(imb) * 0.30 +
                abs(absb) * 0.25 +
                abs(spoof) * 0.20 +
                abs(stacked) * 0.25
            )
        )

        bias = classify(final_score)

        rows.append((
            r["instrument_key"],
            r["ts"],
            safe(r["ltp"]),

            float(imb),
            float(absb),
            float(spoof),
            float(stacked),

            float(final_score),
            float(confidence),

            bias,
            build_reason(r),
        ))

    return rows


def save(rows):
    if not rows:
        return 0

    conn = get_conn()
    cur = conn.cursor()

    sql = f"""
        INSERT INTO {SCHEMA}.{OUT_TABLE} (
            instrument_key,
            ts,
            ltp,

            imbalance_score,
            absorption_score,
            spoof_score,
            stacked_score,

            final_score,
            confidence,

            bias,
            reason
        )
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET
            ts = EXCLUDED.ts,
            ltp = EXCLUDED.ltp,

            imbalance_score = EXCLUDED.imbalance_score,
            absorption_score = EXCLUDED.absorption_score,
            spoof_score = EXCLUDED.spoof_score,
            stacked_score = EXCLUDED.stacked_score,

            final_score = EXCLUDED.final_score,
            confidence = EXCLUDED.confidence,

            bias = EXCLUDED.bias,
            reason = EXCLUDED.reason,

            updated_at = NOW()
    """

    execute_values(cur, sql, rows, page_size=500)
    conn.commit()
    cur.close()
    conn.close()

    return len(rows)


def main():
    setup_db()
    log("🔥 STARTING ORDERFLOW FUSION ENGINE")

    while True:
        try:
            df = fetch_data()

            if df.empty:
                log("📭 No source rows")
                time.sleep(SLEEP_SECONDS)
                continue

            rows = build_rows(df)
            n = save(rows)

            log(f"✅ FUSION saved={n}")

        except KeyboardInterrupt:
            log("🛑 stopped")
            break

        except Exception as e:
            log(f"❌ Error: {e}")

        time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    main()
