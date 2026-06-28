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
FRESH_MINUTES = 720  # after-hours testing; set to 5 before live market

MIN_LTP = 50
MIN_VTT = 100000
MIN_TBQ = 10000
MIN_TSQ = 10000
MIN_LTQ = 10

PROMOTION_MIN_HOLD = 30
PROMOTION_SCORE_MARGIN = 5.0
REMOVED_COOLDOWN_SECONDS = 600
PERSISTENCE_CYCLES = 1

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upstox_market_ranker.log")

logger = logging.getLogger("UPSTOX_MARKET_RANKER_TIER1")
logger.setLevel(logging.INFO)

if not logger.handlers:
    h = RotatingFileHandler(LOG_FILE, maxBytes=20 * 1024 * 1024, backupCount=5)
    h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(h)


PREV_STATE = {}
PROMOTED_STATE = {}
REMOVED_STATE = {}
PERSISTENCE_STATE = {}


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
          AND ltp >= {MIN_LTP}
          AND updated_at > NOW() - interval '{FRESH_MINUTES} minutes'
    """

    conn = get_conn()
    try:
        df = pd.read_sql(q, conn)
    finally:
        conn.close()

    if df.empty:
        return df

    df["ltp"] = df["ltp"].apply(safe_float)
    df["ltq"] = df["ltq"].apply(safe_float)
    df["cp"] = df["cp"].apply(safe_float)
    df["atp"] = df["atp"].apply(safe_float)
    df["vtt"] = df["vtt"].apply(safe_float)
    df["tbq"] = df["tbq"].apply(safe_float)
    df["tsq"] = df["tsq"].apply(safe_float)

    df = df[
        (df["vtt"] >= MIN_VTT)
        & (df["tbq"] >= MIN_TBQ)
        & (df["tsq"] >= MIN_TSQ)
        & (df["ltq"] >= MIN_LTQ)
    ].copy()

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
    ltq_score = math.log10(max(ltq, 1))

    pressure = tbq / tsq if tsq > 0 else 1.0
    pressure_score = max(min((pressure - 1.0) * 10.0, 20.0), -20.0)

    return round(
        abs(change_pct) * 4.0
        + abs(vwap_dist) * 3.0
        + volume_score * 5.0
        + ltq_score * 2.0
        + pressure_score,
        3,
    )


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

    price_velocity = ((now_ltp - prev_ltp) / prev_ltp) * 100 if prev_ltp > 0 else 0.0
    volume_velocity = max(now_vtt - prev_vtt, 0) / elapsed

    buy_depth_velocity = max(now_tbq - prev_tbq, 0) / elapsed
    sell_depth_velocity = max(now_tsq - prev_tsq, 0) / elapsed

    depth_velocity_pressure = (
        buy_depth_velocity / sell_depth_velocity if sell_depth_velocity > 0 else 1.0
    )

    volume_vel_score = math.log10(max(volume_velocity, 1))
    pressure_vel_score = max(
        min((depth_velocity_pressure - 1.0) * 5.0, 15.0),
        -15.0,
    )

    return round(
        abs(price_velocity) * 20.0
        + volume_vel_score * 6.0
        + math.log10(max(now_ltq, 1)) * 2.0
        + pressure_vel_score,
        3,
    )


def confidence_from_score(score):
    return round(max(0.0, min(float(score), 100.0)), 2)


def default_watchlist():
    return {
        "auto_mode": True,
        "max_depth_symbols": TOP_N,
        "locked_symbols": [],
        "manual_symbols": [],
        "auto_promoted_symbols": [],
        "auto_promoted_confidence": {},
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

    fd, tmp = tempfile.mkstemp(dir=str(p.parent), prefix=".watchlist_", suffix=".tmp")

    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)

    os.replace(tmp, path)


def update_persistence(ranked):
    top_candidates = ranked.head(TOP_N * 3)["instrument_key"].tolist()

    for key in top_candidates:
        PERSISTENCE_STATE[key] = PERSISTENCE_STATE.get(key, 0) + 1

    for key in list(PERSISTENCE_STATE.keys()):
        if key not in top_candidates:
            PERSISTENCE_STATE[key] = 0

    eligible = [
        key
        for key, count in PERSISTENCE_STATE.items()
        if count >= PERSISTENCE_CYCLES
    ]

    return eligible


def is_in_cooldown(key):
    removed_at = REMOVED_STATE.get(key)
    if not removed_at:
        return False

    return (time.time() - removed_at) < REMOVED_COOLDOWN_SECONDS


def stable_selection(ranked):
    now = time.time()
    watch = load_watchlist()
    current = watch.get("auto_promoted_symbols", []) or []

    score_map = dict(zip(ranked["instrument_key"], ranked["activity_score"]))
    confidence_map = dict(zip(ranked["instrument_key"], ranked["confidence"]))

    eligible_persistent = set(update_persistence(ranked))

    final = []

    for key in current:
        if key not in score_map:
            REMOVED_STATE[key] = now
            continue

        promoted_at = PROMOTED_STATE.get(key, now)
        held = now - promoted_at

        if held < PROMOTION_MIN_HOLD:
            final.append(key)

    ranked_keys = ranked["instrument_key"].tolist()

    for key in ranked_keys:
        if len(final) >= TOP_N:
            break

        if key in final:
            continue

        if key not in eligible_persistent:
            continue

        if is_in_cooldown(key):
            continue

        if len(final) < TOP_N:
            final.append(key)
            continue

        weakest = min(final, key=lambda x: score_map.get(x, 0))
        weakest_score = score_map.get(weakest, 0)
        candidate_score = score_map.get(key, 0)

        if candidate_score >= weakest_score + PROMOTION_SCORE_MARGIN:
            final.remove(weakest)
            REMOVED_STATE[weakest] = now
            final.append(key)

    for key in current:
        if key not in final:
            REMOVED_STATE[key] = now

    for key in final:
        if key not in PROMOTED_STATE:
            PROMOTED_STATE[key] = now

    for key in list(PROMOTED_STATE.keys()):
        if key not in final:
            del PROMOTED_STATE[key]

    confidence_out = {
        key: confidence_map.get(key, 0)
        for key in final
    }

    return final[:TOP_N], confidence_out


def update_watchlist(promoted, confidence_map):
    state = load_watchlist()
    state["auto_promoted_symbols"] = promoted
    state["auto_promoted_confidence"] = confidence_map
    atomic_write_json(WATCHLIST_FILE, state)


def main_once():
    df = read_ltpc()

    if df.empty:
        log("⚠️ No eligible Upstox LTPC rows after liquidity/freshness filters")
        return

    df["symbol"] = df["instrument_key"].apply(symbol_for_key)
    df["snapshot_score"] = df.apply(snapshot_score, axis=1)
    df["velocity_score"] = df.apply(velocity_score, axis=1)

    df["activity_score"] = (
        df["snapshot_score"] * 0.55
        + df["velocity_score"] * 0.45
    ).round(3)

    df["confidence"] = df["activity_score"].apply(confidence_from_score)

    ranked = df.sort_values("activity_score", ascending=False)

    promoted, confidence_map = stable_selection(ranked)
    update_watchlist(promoted, confidence_map)

    top = ranked[ranked["instrument_key"].isin(promoted)].copy()

    log(f"🏆 Tier1 promoted {len(promoted)}: {top['symbol'].tolist()}")

    cols = [
        "symbol",
        "instrument_key",
        "ltp",
        "vtt",
        "ltq",
        "tbq",
        "tsq",
        "snapshot_score",
        "velocity_score",
        "activity_score",
        "confidence",
        "updated_at",
    ]

    print(top[cols].to_string(index=False))


def main():
    log("🚀 Upstox Market Ranker Tier1 started")

    while True:
        try:
            main_once()

        except KeyboardInterrupt:
            log("🛑 Upstox Market Ranker Tier1 stopped")
            break

        except Exception as e:
            log(f"❌ Ranker error: {e}")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
