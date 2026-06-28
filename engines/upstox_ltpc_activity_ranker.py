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
QUOTE_TABLE = "orderbook_depth_30"
WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"
MAPPING_FILE = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"

REFRESH_SECONDS = 30
TOP_N = 10
FRESH_MINUTES = 5
MIN_LTP = 20

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upstox_ltpc_activity_ranker.log")

logger = logging.getLogger("UPSTOX_LTPC_ACTIVITY_RANKER")
logger.setLevel(logging.INFO)

if not logger.handlers:
    handler = RotatingFileHandler(LOG_FILE, maxBytes=20 * 1024 * 1024, backupCount=5)
    handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(handler)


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


def load_symbol_map():
    df = pd.read_csv(MAPPING_FILE)
    df = df[["instrument_key", "trading_symbol"]].dropna().drop_duplicates()
    return dict(zip(df["instrument_key"], df["trading_symbol"]))


SYMBOL_MAP = load_symbol_map()


def symbol_for_key(key):
    return SYMBOL_MAP.get(str(key), str(key))


def read_upstox_quotes():
    q = f"""
        SELECT
            instrument_key,
            ltp,
            ltq,
            cp,
            atp,
            vtt,
            tbq,
            tsq,
            updated_at
        FROM {SCHEMA}.{QUOTE_TABLE}
        WHERE instrument_key IS NOT NULL
          AND instrument_key LIKE 'NSE_EQ|%%'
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


def calc_score(row):
    ltp = safe_float(row.get("ltp"))
    cp = safe_float(row.get("cp"))
    atp = safe_float(row.get("atp"))
    vtt = safe_float(row.get("vtt"))
    tbq = safe_float(row.get("tbq"))
    tsq = safe_float(row.get("tsq"))
    ltq = safe_float(row.get("ltq"))

    price_momentum = 0.0
    if cp > 0:
        price_momentum = ((ltp - cp) / cp) * 100

    vwap_distance = 0.0
    if atp > 0:
        vwap_distance = ((ltp - atp) / atp) * 100

    volume_score = math.log10(max(vtt, 1))
    trade_impulse = math.log10(max(ltq, 1))

    pressure = 1.0
    if tsq > 0:
        pressure = tbq / tsq

    pressure_score = max(min((pressure - 1.0) * 10, 20), -20)

    score = (
        abs(price_momentum) * 4.0
        + abs(vwap_distance) * 3.0
        + volume_score * 5.0
        + trade_impulse * 2.0
        + pressure_score
    )

    return round(score, 3)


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


def update_watchlist(promoted_keys):
    state = load_watchlist()
    state["auto_promoted_symbols"] = promoted_keys
    atomic_write_json(WATCHLIST_FILE, state)


def main_once():
    df = read_upstox_quotes()

    if df.empty:
        log("⚠️ No fresh Upstox quote/depth rows available")
        return

    df["symbol"] = df["instrument_key"].apply(symbol_for_key)
    df["activity_score"] = df.apply(calc_score, axis=1)

    ranked = df.sort_values("activity_score", ascending=False)
    top = ranked.head(TOP_N)

    promoted = top["instrument_key"].tolist()
    update_watchlist(promoted)

    log(f"🏆 Upstox auto promoted top {len(promoted)} symbols")

    cols = [
        "symbol",
        "instrument_key",
        "ltp",
        "cp",
        "atp",
        "vtt",
        "tbq",
        "tsq",
        "activity_score",
        "updated_at",
    ]

    print(top[cols].to_string(index=False))


def main():
    log("🚀 Upstox LTPC Activity Ranker started")

    while True:
        try:
            main_once()
        except KeyboardInterrupt:
            log("🛑 Upstox LTPC Activity Ranker stopped")
            break
        except Exception as e:
            log(f"❌ Ranker error: {e}")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
