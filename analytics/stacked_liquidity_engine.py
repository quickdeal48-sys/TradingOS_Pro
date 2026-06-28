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
DEPTH_TABLE = "orderbook_depth_30"
OUT_TABLE = "stacked_liquidity_signals_depth30"

SLEEP_SECONDS = 1

MIN_LEVEL_QTY = 5000
MIN_STACKED_LEVELS = 3
TOP_N_LEVELS = 10
MIN_SCORE = 60

LOG_FILE = "/mnt/e/Trading/Logs/stacked_liquidity_engine.log"

logger = logging.getLogger("STACKED_LIQUIDITY_ENGINE")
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

            signal TEXT,
            score REAL,

            side TEXT,
            stacked_levels INTEGER,
            total_stack_qty BIGINT,
            max_level_qty BIGINT,

            nearest_wall_level INTEGER,
            nearest_wall_price REAL,

            reason TEXT,
            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


def fetch_depth():
    conn = get_conn()

    cols = ["instrument_key", "ts", "ltp"]

    for i in range(1, 31):
        cols += [f"bid_p{i}", f"bid_q{i}", f"ask_p{i}", f"ask_q{i}"]

    q = f"""
        SELECT {", ".join(cols)}
        FROM {SCHEMA}.{DEPTH_TABLE}
    """

    df = pd.read_sql(q, conn)
    conn.close()
    return df


def safe_int(x):
    if pd.isna(x):
        return 0
    return int(x)


def safe_float(x):
    if pd.isna(x):
        return 0.0
    return float(x)


def analyze_side(row, side):
    levels = []

    for i in range(1, TOP_N_LEVELS + 1):
        qty = safe_int(row[f"{side}_q{i}"])
        price = safe_float(row[f"{side}_p{i}"])

        if qty >= MIN_LEVEL_QTY:
            levels.append({
                "level": i,
                "qty": qty,
                "price": price,
            })

    if len(levels) < MIN_STACKED_LEVELS:
        return None

    total_qty = sum(x["qty"] for x in levels)
    max_qty = max(x["qty"] for x in levels)
    nearest = min(levels, key=lambda x: x["level"])

    # Score rewards number of stacked levels + size + proximity
    level_score = min(40, len(levels) * 10)
    size_score = min(40, total_qty / (MIN_LEVEL_QTY * MIN_STACKED_LEVELS) * 20)
    proximity_score = max(0, 20 - (nearest["level"] - 1) * 2)

    score = min(100.0, level_score + size_score + proximity_score)

    if score < MIN_SCORE:
        return None

    if side == "bid":
        signal = "STACKED_BID_SUPPORT"
        reason = "Multiple large bid levels stacked near market"
    else:
        signal = "STACKED_ASK_RESISTANCE"
        reason = "Multiple large ask levels stacked near market"

    return {
        "signal": signal,
        "score": score,
        "side": side.upper(),
        "stacked_levels": len(levels),
        "total_stack_qty": total_qty,
        "max_level_qty": max_qty,
        "nearest_wall_level": nearest["level"],
        "nearest_wall_price": nearest["price"],
        "reason": reason,
    }


def compute_signal(row):
    bid = analyze_side(row, "bid")
    ask = analyze_side(row, "ask")

    if bid and ask:
        chosen = bid if bid["score"] >= ask["score"] else ask
    else:
        chosen = bid or ask

    if not chosen:
        return None

    return (
        row["instrument_key"],
        row["ts"],
        safe_float(row["ltp"]),
        chosen["signal"],
        float(chosen["score"]),
        chosen["side"],
        int(chosen["stacked_levels"]),
        int(chosen["total_stack_qty"]),
        int(chosen["max_level_qty"]),
        int(chosen["nearest_wall_level"]),
        float(chosen["nearest_wall_price"]),
        chosen["reason"],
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
            side,
            stacked_levels,
            total_stack_qty,
            max_level_qty,
            nearest_wall_level,
            nearest_wall_price,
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
            stacked_levels = EXCLUDED.stacked_levels,
            total_stack_qty = EXCLUDED.total_stack_qty,
            max_level_qty = EXCLUDED.max_level_qty,
            nearest_wall_level = EXCLUDED.nearest_wall_level,
            nearest_wall_price = EXCLUDED.nearest_wall_price,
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
    log("🔥 STARTING STACKED LIQUIDITY ENGINE DEPTH30")

    while True:
        try:
            df = fetch_depth()

            rows = []
            for _, row in df.iterrows():
                sig = compute_signal(row)
                if sig:
                    rows.append(sig)

            n = save(rows)
            log(f"✅ STACKED_LIQUIDITY saved={n} watched={len(df)}")

        except KeyboardInterrupt:
            log("🛑 Stopped by user")
            break

        except Exception as e:
            log(f"❌ Error: {e}")

        time.sleep(SLEEP_SECONDS)


if __name__ == "__main__":
    main()
