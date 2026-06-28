# -*- coding: utf-8 -*-

import time
import logging
from collections import defaultdict, deque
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
DEPTH_TABLE = "orderbook_depth_30"
OUT_TABLE = "absorption_signals_depth30"

SLEEP_SECONDS = 1
WINDOW_SIZE = 12          # approx last 12 polling samples
MIN_SCORE = 60

LOG_FILE = "/mnt/e/Trading/Logs/absorption_detector.log"

logger = logging.getLogger("ABSORPTION_DETECTOR")
logger.setLevel(logging.INFO)

handler = RotatingFileHandler(LOG_FILE, maxBytes=20 * 1024 * 1024, backupCount=5)
handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

if not logger.handlers:
    logger.addHandler(handler)


history = defaultdict(lambda: deque(maxlen=WINDOW_SIZE))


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

            signal TEXT,
            score REAL,

            price_change REAL,
            bid_refill REAL,
            ask_refill REAL,

            bid_q1 BIGINT,
            bid_q5 BIGINT,
            ask_q1 BIGINT,
            ask_q5 BIGINT,

            reason TEXT,
            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


def fetch_depth():
    conn = get_conn()
    q = f"""
        SELECT
            instrument_key,
            ts,
            ltp,

            bid_q1, bid_q2, bid_q3, bid_q4, bid_q5,
            ask_q1, ask_q2, ask_q3, ask_q4, ask_q5,

            bid_p1,
            ask_p1
        FROM {SCHEMA}.{DEPTH_TABLE}
    """
    df = pd.read_sql(q, conn)
    conn.close()
    return df


def safe_num(x):
    if pd.isna(x):
        return 0.0
    return float(x)


def sum_side(row, side):
    return sum(safe_num(row[f"{side}_q{i}"]) for i in range(1, 6))


def compute_signal(inst, row):
    ltp = safe_num(row["ltp"])
    ts = row["ts"]

    bid_q1 = safe_num(row["bid_q1"])
    ask_q1 = safe_num(row["ask_q1"])
    bid_q5 = sum_side(row, "bid")
    ask_q5 = sum_side(row, "ask")

    snapshot = {
        "ts": ts,
        "ltp": ltp,
        "bid_q1": bid_q1,
        "ask_q1": ask_q1,
        "bid_q5": bid_q5,
        "ask_q5": ask_q5,
        "bid_p1": safe_num(row["bid_p1"]),
        "ask_p1": safe_num(row["ask_p1"]),
    }

    h = history[inst]
    h.append(snapshot)

    if len(h) < 5:
        return None

    first = h[0]
    last = h[-1]

    price_change = last["ltp"] - first["ltp"]

    bid_refill = last["bid_q5"] - min(x["bid_q5"] for x in h)
    ask_refill = last["ask_q5"] - min(x["ask_q5"] for x in h)

    avg_bid = sum(x["bid_q5"] for x in h) / len(h)
    avg_ask = sum(x["ask_q5"] for x in h) / len(h)

    signal = "NONE"
    score = 0.0
    reason = ""

    # BUY ABSORPTION:
    # price stable/down very little, bid depth refills strongly, ask side not dominating.
    if price_change >= -0.20 and bid_refill > avg_bid * 0.25 and avg_bid > avg_ask * 0.8:
        score = min(100.0, 40 + (bid_refill / max(avg_bid, 1)) * 100)
        signal = "BUY_ABSORPTION"
        reason = "Bid side refilling while price holds"

    # SELL ABSORPTION:
    # price stable/up very little, ask depth refills strongly.
    if price_change <= 0.20 and ask_refill > avg_ask * 0.25 and avg_ask > avg_bid * 0.8:
        score2 = min(100.0, 40 + (ask_refill / max(avg_ask, 1)) * 100)
        if score2 > score:
            score = score2
            signal = "SELL_ABSORPTION"
            reason = "Ask side refilling while price holds"

    if signal == "NONE" or score < MIN_SCORE:
        return None

    return (
        inst,
        ts,
        ltp,
        signal,
        score,
        price_change,
        bid_refill,
        ask_refill,
        int(bid_q1),
        int(bid_q5),
        int(ask_q1),
        int(ask_q5),
        reason,
    )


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
            signal,
            score,
            price_change,
            bid_refill,
            ask_refill,
            bid_q1,
            bid_q5,
            ask_q1,
            ask_q5,
            reason
        )
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET
            ts = EXCLUDED.ts,
            ltp = EXCLUDED.ltp,
            signal = EXCLUDED.signal,
            score = EXCLUDED.score,
            price_change = EXCLUDED.price_change,
            bid_refill = EXCLUDED.bid_refill,
            ask_refill = EXCLUDED.ask_refill,
            bid_q1 = EXCLUDED.bid_q1,
            bid_q5 = EXCLUDED.bid_q5,
            ask_q1 = EXCLUDED.ask_q1,
            ask_q5 = EXCLUDED.ask_q5,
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
    log("🔥 STARTING ABSORPTION DETECTOR DEPTH30")

    while True:
        try:
            df = fetch_depth()

            rows = []
            for _, r in df.iterrows():
                inst = r["instrument_key"]
                sig = compute_signal(inst, r)
                if sig:
                    rows.append(sig)

            n = save(rows)
            log(f"✅ ABSORPTION saved={n} watched={len(df)}")

        except KeyboardInterrupt:
            log("🛑 Stopped by user")
            break

        except Exception as e:
            log(f"❌ Error: {e}")

        time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    main()
