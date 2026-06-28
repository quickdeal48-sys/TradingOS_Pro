# -*- coding: utf-8 -*-

import time
import logging
from logging.handlers import RotatingFileHandler

import psycopg2
import pandas as pd


DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
SOURCE_TABLE = "orderbook_depth_30"
SIGNAL_TABLE = "orderflow_signals_depth30"

SLEEP_SECONDS = 2
MIN_TOTAL_QTY = 1000

LOG_FILE = "/mnt/e/Trading/Logs/imbalance_engine.log"

logger = logging.getLogger("IMBALANCE_ENGINE")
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
        CREATE TABLE IF NOT EXISTS {SCHEMA}.{SIGNAL_TABLE} (
            instrument_key TEXT PRIMARY KEY,
            ts TIMESTAMP NOT NULL,
            ltp REAL,

            bid_qty_5 BIGINT,
            ask_qty_5 BIGINT,
            bid_qty_10 BIGINT,
            ask_qty_10 BIGINT,
            bid_qty_30 BIGINT,
            ask_qty_30 BIGINT,

            imbalance_5 REAL,
            imbalance_10 REAL,
            imbalance_30 REAL,

            pressure_score REAL,
            signal TEXT,

            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


def fetch_depth():
    conn = get_conn()

    q = f"""
        SELECT *
        FROM {SCHEMA}.{SOURCE_TABLE}
    """

    df = pd.read_sql(q, conn)
    conn.close()
    return df


def qty_sum(row, prefix, n):
    total = 0
    for i in range(1, n + 1):
        v = row.get(f"{prefix}_q{i}", 0)
        if pd.notna(v):
            total += int(v)
    return total


def calc_imbalance(bid_qty, ask_qty):
    total = bid_qty + ask_qty
    if total <= 0:
        return 0.0
    return (bid_qty - ask_qty) / total


def classify_signal(imb5, imb10, imb30, score):
    if score >= 70 and imb5 > 0.35 and imb10 > 0.25:
        return "STRONG_BUY_PRESSURE"

    if score <= -70 and imb5 < -0.35 and imb10 < -0.25:
        return "STRONG_SELL_PRESSURE"

    if score >= 40:
        return "BUY_PRESSURE"

    if score <= -40:
        return "SELL_PRESSURE"

    return "NEUTRAL"


def build_signals(df):
    rows = []

    for _, r in df.iterrows():
        instrument_key = r["instrument_key"]
        ts = r["ts"]
        ltp = float(r["ltp"] or 0)

        bid5 = qty_sum(r, "bid", 5)
        ask5 = qty_sum(r, "ask", 5)

        bid10 = qty_sum(r, "bid", 10)
        ask10 = qty_sum(r, "ask", 10)

        bid30 = qty_sum(r, "bid", 30)
        ask30 = qty_sum(r, "ask", 30)

        if bid30 + ask30 < MIN_TOTAL_QTY:
            continue

        imb5 = calc_imbalance(bid5, ask5)
        imb10 = calc_imbalance(bid10, ask10)
        imb30 = calc_imbalance(bid30, ask30)

        # weighted near-book pressure
        pressure_score = (
            imb5 * 50.0 +
            imb10 * 30.0 +
            imb30 * 20.0
        )

        signal = classify_signal(imb5, imb10, imb30, pressure_score)

        rows.append((
            instrument_key,
            ts,
            ltp,

            bid5,
            ask5,
            bid10,
            ask10,
            bid30,
            ask30,

            imb5,
            imb10,
            imb30,

            pressure_score,
            signal,
        ))

    return rows


def save_signals(rows):
    if not rows:
        return 0

    conn = get_conn()
    cur = conn.cursor()

    sql = f"""
        INSERT INTO {SCHEMA}.{SIGNAL_TABLE} (
            instrument_key,
            ts,
            ltp,

            bid_qty_5,
            ask_qty_5,
            bid_qty_10,
            ask_qty_10,
            bid_qty_30,
            ask_qty_30,

            imbalance_5,
            imbalance_10,
            imbalance_30,

            pressure_score,
            signal
        )
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET
            ts = EXCLUDED.ts,
            ltp = EXCLUDED.ltp,

            bid_qty_5 = EXCLUDED.bid_qty_5,
            ask_qty_5 = EXCLUDED.ask_qty_5,
            bid_qty_10 = EXCLUDED.bid_qty_10,
            ask_qty_10 = EXCLUDED.ask_qty_10,
            bid_qty_30 = EXCLUDED.bid_qty_30,
            ask_qty_30 = EXCLUDED.ask_qty_30,

            imbalance_5 = EXCLUDED.imbalance_5,
            imbalance_10 = EXCLUDED.imbalance_10,
            imbalance_30 = EXCLUDED.imbalance_30,

            pressure_score = EXCLUDED.pressure_score,
            signal = EXCLUDED.signal,
            updated_at = NOW()
    """

    from psycopg2.extras import execute_values
    execute_values(cur, sql, rows, page_size=500)

    conn.commit()
    cur.close()
    conn.close()

    return len(rows)


def main():
    setup_db()
    log("🔥 STARTING DEPTH30 IMBALANCE ENGINE")

    while True:
        try:
            df = fetch_depth()

            if df.empty:
                log("📭 No depth rows yet")
                time.sleep(SLEEP_SECONDS)
                continue

            rows = build_signals(df)
            n = save_signals(rows)

            log(f"✅ IMBALANCE saved={n} source_rows={len(df)}")

        except KeyboardInterrupt:
            log("🛑 Stopped by user")
            break

        except Exception as e:
            log(f"❌ Error: {e}")

        time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    main()
