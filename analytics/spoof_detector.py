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
OUT_TABLE = "spoof_signals_depth30"

SLEEP_SECONDS = 1
WINDOW_SIZE = 10

MIN_WALL_QTY = 5000
MIN_DISAPPEAR_RATIO = 0.70
MAX_PRICE_MOVE = 0.30
MIN_SCORE = 60

LOG_FILE = "/mnt/e/Trading/Logs/spoof_detector.log"

logger = logging.getLogger("SPOOF_DETECTOR")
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

            side TEXT,
            level_no INTEGER,
            wall_price REAL,

            max_qty BIGINT,
            current_qty BIGINT,
            disappear_ratio REAL,
            price_change REAL,

            reason TEXT,
            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


def fetch_depth():
    conn = get_conn()

    cols = [
        "instrument_key", "ts", "ltp",
    ]

    for i in range(1, 31):
        cols += [f"bid_p{i}", f"bid_q{i}", f"ask_p{i}", f"ask_q{i}"]

    q = f"""
        SELECT {", ".join(cols)}
        FROM {SCHEMA}.{DEPTH_TABLE}
    """

    df = pd.read_sql(q, conn)
    conn.close()
    return df


def safe_float(x):
    if pd.isna(x):
        return 0.0
    return float(x)


def safe_int(x):
    if pd.isna(x):
        return 0
    return int(x)


def snapshot_from_row(row):
    snap = {
        "ts": row["ts"],
        "ltp": safe_float(row["ltp"]),
        "levels": []
    }

    for i in range(1, 31):
        snap["levels"].append({
            "level": i,

            "bid_p": safe_float(row[f"bid_p{i}"]),
            "bid_q": safe_int(row[f"bid_q{i}"]),

            "ask_p": safe_float(row[f"ask_p{i}"]),
            "ask_q": safe_int(row[f"ask_q{i}"]),
        })

    return snap


def detect_side(inst, side):
    h = history[inst]
    if len(h) < 4:
        return None

    first_ltp = h[0]["ltp"]
    last_ltp = h[-1]["ltp"]
    price_change = last_ltp - first_ltp

    best = None

    for level in range(1, 31):
        idx = level - 1

        if side == "BID":
            qty_series = [x["levels"][idx]["bid_q"] for x in h]
            price_series = [x["levels"][idx]["bid_p"] for x in h]
        else:
            qty_series = [x["levels"][idx]["ask_q"] for x in h]
            price_series = [x["levels"][idx]["ask_p"] for x in h]

        max_qty = max(qty_series)
        current_qty = qty_series[-1]

        if max_qty < MIN_WALL_QTY:
            continue

        disappear_ratio = (max_qty - current_qty) / max(max_qty, 1)

        if disappear_ratio < MIN_DISAPPEAR_RATIO:
            continue

        wall_price = price_series[qty_series.index(max_qty)]

        if abs(price_change) > MAX_PRICE_MOVE:
            continue

        # For spoof: wall vanishes while price does not meaningfully trade through.
        score = min(100.0, disappear_ratio * 100)

        if score < MIN_SCORE:
            continue

        if side == "BID":
            signal = "SPOOF_BID_REMOVED"
            reason = "Large bid wall disappeared without meaningful downside price movement"
        else:
            signal = "SPOOF_ASK_REMOVED"
            reason = "Large ask wall disappeared without meaningful upside price movement"

        candidate = (
            inst,
            h[-1]["ts"],
            last_ltp,
            signal,
            score,
            side,
            level,
            wall_price,
            int(max_qty),
            int(current_qty),
            float(disappear_ratio),
            float(price_change),
            reason,
        )

        if best is None or candidate[4] > best[4]:
            best = candidate

    return best


def compute_signal(inst, row):
    snap = snapshot_from_row(row)
    history[inst].append(snap)

    bid_sig = detect_side(inst, "BID")
    ask_sig = detect_side(inst, "ASK")

    if bid_sig and ask_sig:
        return bid_sig if bid_sig[4] >= ask_sig[4] else ask_sig

    return bid_sig or ask_sig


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
            side,
            level_no,
            wall_price,
            max_qty,
            current_qty,
            disappear_ratio,
            price_change,
            reason
        )
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET
            ts = EXCLUDED.ts,
            ltp = EXCLUDED.ltp,
            signal = EXCLUDED.signal,
            score = EXCLUDED.score,
            side = EXCLUDED.side,
            level_no = EXCLUDED.level_no,
            wall_price = EXCLUDED.wall_price,
            max_qty = EXCLUDED.max_qty,
            current_qty = EXCLUDED.current_qty,
            disappear_ratio = EXCLUDED.disappear_ratio,
            price_change = EXCLUDED.price_change,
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
    log("🔥 STARTING SPOOF DETECTOR DEPTH30")

    while True:
        try:
            df = fetch_depth()

            rows = []
            for _, row in df.iterrows():
                inst = row["instrument_key"]
                sig = compute_signal(inst, row)
                if sig:
                    rows.append(sig)

            n = save(rows)
            log(f"✅ SPOOF saved={n} watched={len(df)}")

        except KeyboardInterrupt:
            log("🛑 Stopped by user")
            break

        except Exception as e:
            log(f"❌ Error: {e}")

        time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    main()
