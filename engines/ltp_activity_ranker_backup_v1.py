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


DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
QUOTE_TABLE = "dhan_quote_state"

MAPPING_FILE = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"
WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"

REFRESH_SECONDS = 30
TOP_N = 10
MIN_LTP = 20
MIN_VOLUME = 10000

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "ltp_activity_ranker.log")

logger = logging.getLogger("LTP_ACTIVITY_RANKER")
logger.setLevel(logging.INFO)

handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=20 * 1024 * 1024,
    backupCount=5,
)
handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

if not logger.handlers:
    logger.addHandler(handler)


def log(msg):
    print(msg, flush=True)
    logger.info(msg)


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def load_symbol_mapping():
    df = pd.read_csv(MAPPING_FILE)
    df = df[["instrument_key", "trading_symbol"]].dropna().drop_duplicates()
    key_to_symbol = dict(zip(df["instrument_key"], df["trading_symbol"]))
    return key_to_symbol


KEY_TO_SYMBOL = load_symbol_mapping()


def symbol_for_key(instrument_key):
    return KEY_TO_SYMBOL.get(str(instrument_key), str(instrument_key))


def read_quotes():
    q = f"""
        SELECT
            instrument_key,
            last_ts,
            ltp,
            ltq,
            atp,
            volume,
            total_sell_qty,
            total_buy_qty,
            day_open,
            day_close,
            day_high,
            day_low,
            updated_at
        FROM {SCHEMA}.{QUOTE_TABLE}
        WHERE ltp IS NOT NULL
          AND ltp > {MIN_LTP}
          AND volume IS NOT NULL
          AND volume >= {MIN_VOLUME}
        ORDER BY updated_at DESC
    """

    conn = get_conn()
    try:
        df = pd.read_sql(q, conn)
    finally:
        conn.close()

    return df


def safe_float(x, default=0.0):
    try:
        if pd.isna(x):
            return default
        return float(x)
    except Exception:
        return default


def calc_score(row):
    ltp = safe_float(row.get("ltp"))
    volume = safe_float(row.get("volume"))
    buy_qty = safe_float(row.get("total_buy_qty"))
    sell_qty = safe_float(row.get("total_sell_qty"))
    day_open = safe_float(row.get("day_open"))
    day_close = safe_float(row.get("day_close"))
    day_high = safe_float(row.get("day_high"))
    day_low = safe_float(row.get("day_low"))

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

    vol_score = math.log10(max(volume, 1))

    buy_pressure = 1.0
    if sell_qty > 0:
        buy_pressure = buy_qty / sell_qty

    pressure_score = max(min((buy_pressure - 1.0) * 10, 20), -20)

    score = (
        abs(momentum) * 3.0
        + abs(intraday_move) * 2.0
        + range_expansion * 1.5
        + vol_score * 5.0
        + pressure_score
    )

    return round(score, 3)


def rank_activity(df):
    if df.empty:
        return df

    df = df.copy()
    df["symbol"] = df["instrument_key"].apply(symbol_for_key)
    df["activity_score"] = df.apply(calc_score, axis=1)

    df = df.sort_values("activity_score", ascending=False)

    return df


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
        prefix=".active_watchlist_",
        suffix=".tmp",
    )

    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    os.replace(tmp_path, path)


def update_watchlist(promoted_symbols):
    state = load_watchlist()

    state["auto_promoted_symbols"] = promoted_symbols

    if "manual_symbols" not in state:
        state["manual_symbols"] = []

    if "locked_symbols" not in state:
        state["locked_symbols"] = []

    if "auto_mode" not in state:
        state["auto_mode"] = True

    if "max_depth_symbols" not in state:
        state["max_depth_symbols"] = 10

    atomic_write_json(WATCHLIST_FILE, state)

    return state


def main_once():
    df = read_quotes()

    if df.empty:
        log("⚠️ No quote data available for ranking")
        return

    ranked = rank_activity(df)
    top = ranked.head(TOP_N)

    promoted = top["symbol"].tolist()

    update_watchlist(promoted)

    log(f"🏆 Auto promoted top {len(promoted)}: {promoted}")

    out_cols = [
        "symbol",
        "instrument_key",
        "ltp",
        "volume",
        "total_buy_qty",
        "total_sell_qty",
        "day_open",
        "day_close",
        "activity_score",
        "updated_at",
    ]

    print(top[out_cols].to_string(index=False))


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
