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
LTPC_TABLE = "upstox_ltpc_state"

WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"
MAPPING_FILE = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"

REFRESH_SECONDS = 10
TOP_N = 10
FRESH_MINUTES = 720
MIN_LTP = 20

# =========================
# ANTI-THRASHING CONTROLS
# =========================
PROMOTION_MIN_HOLD = 90        # seconds
PROMOTION_SCORE_MARGIN = 15.0  # score delta required

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upstox_market_ranker.log")

logger = logging.getLogger("UPSTOX_MARKET_RANKER")
logger.setLevel(logging.INFO)

if not logger.handlers:
    h = RotatingFileHandler(
        LOG_FILE,
        maxBytes=20 * 1024 * 1024,
        backupCount=5,
    )
    h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(h)


PREV_STATE = {}
PROMOTED_STATE = {}   # instrument_key -> promotion_time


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


def read_ltpc():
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
        FROM {SCHEMA}.{LTPC_TABLE}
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


def snapshot_score(row):
    ltp = safe_float(row.get("ltp"))
    cp = safe_float(row.get("cp"))
    atp = safe_float(row.get("atp"))
    vtt = safe_float(row.get("vtt"))
    ltq = safe_float(row.get("ltq"))
    tbq = safe_float(row.get("tbq"))
    tsq = safe_float(row.get("tsq"))

    change_pct = ((ltp - cp) / cp) * 100 if cp > 0 else 0.0
    vwap_dist = ((ltp - atp) / atp) * 100 if atp > 0 else 0.0

    volume_score = math.log10(max(vtt, 1))
    ltq_impulse = math.log10(max(ltq, 1))

    pressure = tbq / tsq if tsq > 0 else 1.0
    pressure_score = max(min((pressure - 1.0) * 10.0, 20.0), -20.0)

    score = (
        abs(change_pct) * 4.0
        + abs(vwap_dist) * 3.0
        + volume_score * 5.0
        + ltq_impulse * 2.0
        + pressure_score
    )

    return round(score, 3)


def velocity_score(row):
    key = row["instrument_key"]

    now_ltp = safe_float(row.get("ltp"))
    now_vtt = safe_float(row.get("vtt"))
    now_ltq = safe_float(row.get("ltq"))
    now_tbq = safe_float(row.get("tbq"))
    now_tsq = safe_float(row.get("tsq"))

    prev = PREV_STATE.get(key)

    PREV_STATE[key] = {
        "ltp": now_ltp,
        "vtt": now_vtt,
        "ltq": now_ltq,
        "tbq": now_tbq,
        "tsq": now_tsq,
        "time": time.time(),
    }

    if not prev:
        return 0.0

    elapsed = max(time.time() - prev.get("time", time.time()), 1)

    prev_ltp = safe_float(prev.get("ltp"))
    prev_vtt = safe_float(prev.get("vtt"))
    prev_tbq = safe_float(prev.get("tbq"))
    prev_tsq = safe_float(prev.get("tsq"))

    price_velocity = 0.0
    if prev_ltp > 0:
        price_velocity = ((now_ltp - prev_ltp) / prev_ltp) * 100

    volume_velocity = max(now_vtt - prev_vtt, 0) / elapsed

    buy_depth_velocity = max(now_tbq - prev_tbq, 0) / elapsed
    sell_depth_velocity = max(now_tsq - prev_tsq, 0) / elapsed

    depth_pressure_velocity = 0.0
    if sell_depth_velocity > 0:
        depth_pressure_velocity = buy_depth_velocity / sell_depth_velocity

    volume_vel_score = math.log10(max(volume_velocity, 1))
    buy_vel_score = max(min((depth_pressure_velocity - 1.0) * 5.0, 15.0), -15.0)

    score = (
        abs(price_velocity) * 20.0
        + volume_vel_score * 6.0
        + math.log10(max(now_ltq, 1)) * 2.0
        + buy_vel_score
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
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)

    fd, tmp = tempfile.mkstemp(
        dir=str(p.parent),
        prefix=".watchlist_",
        suffix=".tmp",
    )

    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    os.replace(tmp, path)


def stable_selection(ranked):
    global PROMOTED_STATE

    now = time.time()
    current_watchlist = load_watchlist()
    current_promoted = current_watchlist.get("auto_promoted_symbols", [])

    score_map = dict(
        zip(
            ranked["instrument_key"],
            ranked["activity_score"]
        )
    )

    final = []

    for key in current_promoted:
        if key not in score_map:
            continue

        promoted_at = PROMOTED_STATE.get(key, now)
        held = now - promoted_at

        if held < PROMOTION_MIN_HOLD:
            final.append(key)

    ranked_keys = ranked["instrument_key"].tolist()

    for candidate in ranked_keys:
        if len(final) >= TOP_N:
            break

        if candidate in final:
            continue

        if len(final) < TOP_N:
            final.append(candidate)
            continue

        weakest = min(final, key=lambda x: score_map.get(x, 0))
        weakest_score = score_map.get(weakest, 0)
        candidate_score = score_map.get(candidate, 0)

        if candidate_score >= weakest_score + PROMOTION_SCORE_MARGIN:
            final.remove(weakest)
            final.append(candidate)

    for key in final:
        if key not in PROMOTED_STATE:
            PROMOTED_STATE[key] = now

    for key in list(PROMOTED_STATE.keys()):
        if key not in final:
            del PROMOTED_STATE[key]

    return final


def update_watchlist(promoted):
    state = load_watchlist()
    state["auto_promoted_symbols"] = promoted
    atomic_write_json(WATCHLIST_FILE, state)


def main_once():
    df = read_ltpc()

    if df.empty:
        log("⚠️ No fresh Upstox LTPC rows available")
        return

    df["symbol"] = df["instrument_key"].apply(symbol_for_key)
    df["snapshot_score"] = df.apply(snapshot_score, axis=1)
    df["velocity_score"] = df.apply(velocity_score, axis=1)

    df["activity_score"] = (
        df["snapshot_score"] * 0.55
        + df["velocity_score"] * 0.45
    ).round(3)

    ranked = df.sort_values("activity_score", ascending=False)

    promoted = stable_selection(ranked)
    update_watchlist(promoted)

    top = ranked[ranked["instrument_key"].isin(promoted)]

    log(
        f"🏆 Stable promoted top {len(promoted)} to D30: "
        f"{top['symbol'].tolist()}"
    )

    cols = [
        "symbol",
        "instrument_key",
        "ltp",
        "snapshot_score",
        "velocity_score",
        "activity_score",
        "updated_at",
    ]

    print(top[cols].to_string(index=False))


def main():
    log("🚀 Upstox Stable Velocity Market Ranker started")

    while True:
        try:
            main_once()

        except KeyboardInterrupt:
            log("🛑 Ranker stopped")
            break

        except Exception as e:
            log(f"❌ Ranker error: {e}")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
