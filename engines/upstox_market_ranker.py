# -*- coding: utf-8 -*-

import os
import json
import time
import math
import logging
import tempfile
from pathlib import Path
from collections import deque
from logging.handlers import RotatingFileHandler

import pandas as pd
from sqlalchemy import create_engine, text


DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

DB_URL = (
    f"postgresql+psycopg2://{DB_CONFIG['user']}:{DB_CONFIG['password']}"
    f"@{DB_CONFIG['host']}:{DB_CONFIG['port']}/{DB_CONFIG['database']}"
)

ENGINE = create_engine(
    DB_URL,
    pool_size=5,
    max_overflow=5,
    pool_pre_ping=True,
    pool_recycle=1800,
)

SCHEMA = "trading_os_pro"
LTPC_TABLE = "upstox_ltpc_state"

WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"
MAPPING_FILE = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"

REFRESH_SECONDS = 10
TOP_N = 10

FRESH_MINUTES = 5  # after-hours testing; set to 5 before live market

MIN_LTP = 50
MIN_VTT = 100000
MIN_TBQ = 10000
MIN_TSQ = 10000
MIN_LTQ = 100  # after-hours testing; set to 100 before live market

PROMOTION_MIN_HOLD = 300
PROMOTION_SCORE_MARGIN = 25.0
REMOVED_COOLDOWN_SECONDS = 600
PERSISTENCE_CYCLES = 3

WINDOWS = [10, 30, 60, 180]
MAX_HISTORY_SECONDS = 240

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upstox_market_ranker.log")

logger = logging.getLogger("UPSTOX_MARKET_RANKER_PHASE2H")
logger.setLevel(logging.INFO)

if not logger.handlers:
    h = RotatingFileHandler(LOG_FILE, maxBytes=20 * 1024 * 1024, backupCount=5)
    h.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))
    logger.addHandler(h)


HISTORY = {}
PROMOTED_STATE = {}
REMOVED_STATE = {}
PERSISTENCE_STATE = {}


def log(msg):
    print(msg, flush=True)
    logger.info(msg)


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
    q = text(f"""
        SELECT
            instrument_key,
            ts,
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
          AND ltp >= :min_ltp
          AND updated_at > NOW() - (:fresh_minutes || ' minutes')::interval
    """)

    with ENGINE.connect() as conn:
        df = pd.read_sql(
            q,
            conn,
            params={
                "min_ltp": MIN_LTP,
                "fresh_minutes": FRESH_MINUTES,
            },
        )

    if df.empty:
        return df

    for col in ["ltp", "ltq", "cp", "atp", "vtt", "tbq", "tsq"]:
        df[col] = df[col].apply(safe_float)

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


def update_history(row):
    key = row["instrument_key"]
    now = time.time()

    if key not in HISTORY:
        HISTORY[key] = deque()

    HISTORY[key].append({
        "time": now,
        "ltp": safe_float(row.get("ltp")),
        "vtt": safe_float(row.get("vtt")),
        "ltq": safe_float(row.get("ltq")),
        "tbq": safe_float(row.get("tbq")),
        "tsq": safe_float(row.get("tsq")),
    })

    while HISTORY[key] and now - HISTORY[key][0]["time"] > MAX_HISTORY_SECONDS:
        HISTORY[key].popleft()


def find_old_point(history, seconds):
    if not history:
        return None

    target_time = time.time() - seconds
    candidate = None

    for item in history:
        if item["time"] <= target_time:
            candidate = item
        else:
            break

    return candidate or history[0]


def velocity_for_window(key, seconds):
    hist = HISTORY.get(key)

    if not hist or len(hist) < 2:
        return {
            "price_velocity": 0.0,
            "volume_velocity": 0.0,
            "depth_pressure_velocity": 0.0,
            "ltq_impulse": 0.0,
        }

    latest = hist[-1]
    old = find_old_point(hist, seconds)

    if not old:
        return {
            "price_velocity": 0.0,
            "volume_velocity": 0.0,
            "depth_pressure_velocity": 0.0,
            "ltq_impulse": 0.0,
        }

    elapsed = max(latest["time"] - old["time"], 1)

    old_ltp = safe_float(old.get("ltp"))
    new_ltp = safe_float(latest.get("ltp"))

    price_velocity = ((new_ltp - old_ltp) / old_ltp) * 100 if old_ltp > 0 else 0.0

    volume_velocity = max(
        safe_float(latest.get("vtt")) - safe_float(old.get("vtt")),
        0.0,
    ) / elapsed

    buy_depth_velocity = max(
        safe_float(latest.get("tbq")) - safe_float(old.get("tbq")),
        0.0,
    ) / elapsed

    sell_depth_velocity = max(
        safe_float(latest.get("tsq")) - safe_float(old.get("tsq")),
        0.0,
    ) / elapsed

    depth_pressure_velocity = (
        buy_depth_velocity / sell_depth_velocity
        if sell_depth_velocity > 0
        else 1.0
    )

    ltq_impulse = math.log10(max(safe_float(latest.get("ltq")), 1))

    return {
        "price_velocity": price_velocity,
        "volume_velocity": volume_velocity,
        "depth_pressure_velocity": depth_pressure_velocity,
        "ltq_impulse": ltq_impulse,
    }


def score_velocity_component(v):
    volume_score = math.log10(max(v["volume_velocity"], 1))
    pressure_score = max(
        min((v["depth_pressure_velocity"] - 1.0) * 5.0, 15.0),
        -15.0,
    )

    return (
        abs(v["price_velocity"]) * 20.0
        + volume_score * 6.0
        + v["ltq_impulse"] * 2.0
        + pressure_score
    )


def multi_timeframe_velocity_score(row):
    key = row["instrument_key"]
    update_history(row)

    v10 = velocity_for_window(key, 10)
    v30 = velocity_for_window(key, 30)
    v60 = velocity_for_window(key, 60)
    v180 = velocity_for_window(key, 180)

    s10 = score_velocity_component(v10)
    s30 = score_velocity_component(v30)
    s60 = score_velocity_component(v60)
    s180 = score_velocity_component(v180)

    acceleration_bonus = 0.0

    if abs(v10["price_velocity"]) > abs(v30["price_velocity"]) > abs(v60["price_velocity"]):
        acceleration_bonus += 10.0

    if v10["volume_velocity"] > v30["volume_velocity"] > v60["volume_velocity"]:
        acceleration_bonus += 8.0

    return round(
        s10 * 0.35
        + s30 * 0.30
        + s60 * 0.20
        + s180 * 0.15
        + acceleration_bonus,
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

    return {
        key
        for key, count in PERSISTENCE_STATE.items()
        if count >= PERSISTENCE_CYCLES
    }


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

    eligible_persistent = update_persistence(ranked)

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

    confidence_out = {key: confidence_map.get(key, 0) for key in final}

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
    df["velocity_score"] = df.apply(multi_timeframe_velocity_score, axis=1)

    df["activity_score"] = (
        df["snapshot_score"] * 0.45
        + df["velocity_score"] * 0.55
    ).round(3)

    df["confidence"] = df["activity_score"].apply(confidence_from_score)

    ranked = df.sort_values("activity_score", ascending=False)

    promoted, confidence_map = stable_selection(ranked)
    update_watchlist(promoted, confidence_map)

    top = ranked[ranked["instrument_key"].isin(promoted)].copy()

    log(f"🏆 Phase2H promoted {len(promoted)}: {top['symbol'].tolist()}")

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
    log("🚀 Upstox Market Ranker Phase2H started")

    while True:
        try:
            main_once()

        except KeyboardInterrupt:
            log("🛑 Upstox Market Ranker Phase2H stopped")
            break

        except Exception as e:
            log(f"❌ Ranker error: {e}")

        time.sleep(REFRESH_SECONDS)


if __name__ == "__main__":
    main()
