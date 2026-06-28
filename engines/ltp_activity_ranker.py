# -*- coding: utf-8 -*-

import os
import json
import time
import math
import logging
import tempfile
from pathlib import Path
from logging.handlers import RotatingFileHandler

import pandas as pd
import psycopg2


# =========================================================
# CONFIG
# =========================================================
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
QUOTE_TABLE = "dhan_quote_state"

WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"

REFRESH_SECONDS = 30
TOP_N = 10
MIN_LTP = 20
FRESH_MINUTES = 60

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(LOG_DIR, "ltp_activity_ranker.log")

logger = logging.getLogger("LTP_ACTIVITY_RANKER")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = RotatingFileHandler(
        LOG_FILE,
        maxBytes=20 * 1024 * 1024,
        backupCount=5,
    )
    handler.setFormatter(
        logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")
    )
    logger.addHandler(handler)


# =========================================================
# HELPERS
# =========================================================
def log(msg):
    print(msg, flush=True)
    logger.info(msg)


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def safe_float(x):
    try:
        if pd.isna(x):
            return 0.0
        return float(x)
    except Exception:
        return 0.0


# =========================================================
# DATA LOAD
# =========================================================
def read_quotes():
    q = f"""
        SELECT
            security_id,
            ltp,
            volume,
            total_sell_qty,
            total_buy_qty,
            day_open,
            day_close,
            day_high,
            day_low,
            updated_at
        FROM {SCHEMA}.{QUOTE_TABLE}
        WHERE security_id IS NOT NULL
          AND security_id LIKE 'NSE_EQ|%%'
          AND ltp IS NOT NULL
          AND ltp > {MIN_LTP}
          AND updated_at > NOW() - interval '{FRESH_MINUTES} minutes'
    """

    conn = get_conn()

    try:
        df = pd.read_sql(q, conn)
    finally:
        conn.close()

    return df


# =========================================================
# SCORING
# =========================================================
def calc_score(row):
    ltp = safe_float(row["ltp"])
    volume = safe_float(row["volume"])
    buy_qty = safe_float(row["total_buy_qty"])
    sell_qty = safe_float(row["total_sell_qty"])
    day_open = safe_float(row["day_open"])
    day_close = safe_float(row["day_close"])
    day_high = safe_float(row["day_high"])
    day_low = safe_float(row["day_low"])

    prev_close = day_close if day_close > 0 else day_open

    momentum = 0.0
    if prev_close > 0:
        momentum = ((ltp - prev_close) / prev_close) * 100

    intraday_move = 0.0
    if day_open > 0:
        intraday_move = ((ltp - day_open) / day_open) * 100

    range_expansion = 0.0
    if day_low > 0:
        range_expansion = ((day_high - day_low) / day_low) * 100

    volume_score = math.log10(max(volume, 1))

    buy_pressure = 1.0
    if sell_qty > 0:
        buy_pressure = buy_qty / sell_qty

    pressure_score = max(min((buy_pressure - 1.0) * 10, 20), -20)

    score = (
        abs(momentum) * 3.0
        + abs(intraday_move) * 2.0
        + range_expansion * 1.5
        + volume_score * 5.0
        + pressure_score
    )

    return round(score, 3)


# =========================================================
# WATCHLIST JSON
# =========================================================
def default_watchlist():
    return {
        "auto_mode": True,
        "max_depth_symbols": 10,
        "locked_symbols": [],
        "manual_symbols": [],
        "auto_promoted_symbols": [],
    }


def load_watchlist():
    if not os.path.exists(WATCHLIST_FILE):
        return default_watchlist()

    try:
        with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)

        base = default_watchlist()
        base.update(data)
        return base

    except Exception:
        return default_watchlist()


def atomic_write_json(path, data):
    path_obj = Path(path)
    path_obj.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(
        dir=str(path_obj.parent),
        prefix=".watchlist_",
        suffix=".tmp",
    )

    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    os.replace(tmp_path, path)


def update_watchlist(promoted):
    state = load_watchlist()

    state["auto_promoted_symbols"] = promoted

    atomic_write_json(WATCHLIST_FILE, state)


# =========================================================
# MAIN WORK
# =========================================================
def main_once():
    df = read_quotes()

    if df.empty:
        log("⚠️ No eligible quotes")
        return

    df["activity_score"] = df.apply(calc_score, axis=1)

    ranked = df.sort_values("activity_score", ascending=False)

    top = ranked.head(TOP_N)

    promoted = top["security_id"].tolist()

    update_watchlist(promoted)

    log(f"🏆 Auto promoted top {len(promoted)} symbols")

    display_cols = [
        "security_id",
        "ltp",
        "volume",
        "total_buy_qty",
        "total_sell_qty",
        "activity_score",
        "updated_at",
    ]

    print(top[display_cols].to_string(index=False))


# =========================================================
# LOOP
# =========================================================
def main():
    log("🚀 LTP Activity Ranker started")

    while True:
        try:
            main_once()

        except KeyboardInterrupt:
            log("🛑 LTP Activity Ranker stopped")
            break

        except Exception as e:
            log(f"❌ Ranker error: {e}")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
