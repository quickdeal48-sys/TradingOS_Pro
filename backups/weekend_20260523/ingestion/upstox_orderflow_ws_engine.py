# -*- coding: utf-8 -*-

import os
import sys
import json
import time
import uuid
import random
import signal
import asyncio
import logging
import threading
from queue import Queue, Empty
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from logging.handlers import RotatingFileHandler

import requests
import websockets
import psycopg2
import pandas as pd
from psycopg2.extras import execute_values

PROTO_DIR = Path("/mnt/d/Trading/scripts/intraday")
sys.path.append(str(PROTO_DIR))
import MarketDataFeed_pb2 as market_data_pb2


# =========================
# CONFIG
# =========================
TOKEN_PATH = "/mnt/d/Trading/UpstoxToken/token.json"
WS_AUTH_URL = "https://api.upstox.com/v3/feed/market-data-feed/authorize"

MAPPING_FILE = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"
WATCHLIST_FILE = "/mnt/e/Trading/TradingOS_Pro/dashboard/active_watchlist.json"

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
LTPC_TABLE = "upstox_ltpc_state"
D30_TABLE = "orderbook_depth_30"

IST = ZoneInfo("Asia/Kolkata")
RUNNING = True

LTPC_MODE = "ltpc"
D30_MODE = "full_d30"

LTPC_CHUNK_SIZE = 500
WATCHLIST_POLL_SECONDS = 10

QUEUE_MAX = 200000
BATCH_SIZE = 500
FLUSH_INTERVAL = 0.10

DEFAULT_D30_KEYS = [
    "NSE_EQ|INE002A01018",  # RELIANCE
    "NSE_EQ|INE040A01034",  # HDFCBANK
    "NSE_EQ|INE090A01021",  # ICICIBANK
    "NSE_EQ|INE062A01020",  # SBIN
    "NSE_EQ|INE009A01021",  # INFY
    "NSE_EQ|INE467B01029",  # TCS
    "NSE_EQ|INE238A01034",  # AXISBANK
    "NSE_EQ|INE237A01028",  # KOTAKBANK
    "NSE_EQ|INE296A01024",  # BAJFINANCE
    "NSE_EQ|INE018A01030",  # LT
]

ltpc_queue = Queue(maxsize=QUEUE_MAX)
d30_queue = Queue(maxsize=QUEUE_MAX)


# =========================
# LOGGING
# =========================
LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upstox_orderflow_ws_engine.log")

logger = logging.getLogger("UPSTOX_HYBRID_WS")
logger.setLevel(logging.INFO)

handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=50 * 1024 * 1024,
    backupCount=5,
)

handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

if not logger.handlers:
    logger.addHandler(handler)


def log_info(msg):
    print(msg, flush=True)
    logger.info(msg)


def log_warn(msg):
    print(msg, flush=True)
    logger.warning(msg)


def log_error(msg):
    print(msg, flush=True)
    logger.error(msg)


def stop_signal(sig, frame):
    global RUNNING
    RUNNING = False


signal.signal(signal.SIGINT, stop_signal)
signal.signal(signal.SIGTERM, stop_signal)


# =========================
# TIME
# =========================
def now_ist():
    return datetime.now(IST)


def parse_ltt(ltt):
    try:
        if ltt in (None, "", 0, "0"):
            return now_ist()

        x = int(float(ltt))

        if x > 1_000_000_000_000_000:
            x = x / 1_000_000_000.0
        elif x > 1_000_000_000_000:
            x = x / 1_000_000.0
        elif x > 10_000_000_000:
            x = x / 1000.0

        dt = datetime.fromtimestamp(x, tz=timezone.utc).astimezone(IST)

        if dt.year < 2020:
            return now_ist()

        return dt

    except Exception:
        return now_ist()


# =========================
# DB
# =========================
def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


def setup_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.{LTPC_TABLE} (
            instrument_key TEXT PRIMARY KEY,
            ts TIMESTAMP,
            ltp NUMERIC,
            ltq NUMERIC,
            cp NUMERIC,
            atp NUMERIC,
            vtt NUMERIC,
            tbq NUMERIC,
            tsq NUMERIC,
            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    cur.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_{LTPC_TABLE}_updated_at
        ON {SCHEMA}.{LTPC_TABLE}(updated_at DESC);
    """)

    conn.commit()
    cur.close()
    conn.close()

    log_info("✅ Hybrid WS DB tables ready")


# =========================
# TOKEN / WS
# =========================
def load_token():
    with open(TOKEN_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    token = data.get("access_token") or data.get("accessToken") or data.get("token")

    if not token:
        raise RuntimeError(f"No access token found in {TOKEN_PATH}")

    return token


def get_ws_url(token):
    r = requests.get(
        WS_AUTH_URL,
        headers={"Authorization": f"Bearer {token}"},
        timeout=20,
    )
    r.raise_for_status()
    return r.json()["data"]["authorized_redirect_uri"]


# =========================
# SYMBOL MAP
# =========================
def load_universe():
    df = pd.read_csv(MAPPING_FILE)
    df = df[["instrument_key", "trading_symbol"]].dropna().drop_duplicates()
    df["instrument_key"] = df["instrument_key"].astype(str)
    df["trading_symbol"] = df["trading_symbol"].astype(str).str.upper()

    keys = df["instrument_key"].tolist()
    key_to_symbol = dict(zip(df["instrument_key"], df["trading_symbol"]))
    symbol_to_key = dict(zip(df["trading_symbol"], df["instrument_key"]))

    return keys, key_to_symbol, symbol_to_key


LTPC_UNIVERSE_KEYS, KEY_TO_SYMBOL, SYMBOL_TO_KEY = load_universe()


def symbol_for_key(key):
    return KEY_TO_SYMBOL.get(str(key), str(key))


def key_for_symbol(symbol_or_key):
    if not symbol_or_key:
        return None

    text = str(symbol_or_key).strip().upper()

    if text.startswith("NSE_EQ|"):
        return text

    return SYMBOL_TO_KEY.get(text)


# =========================
# WATCHLIST
# =========================
def default_watchlist_state():
    return {
        "auto_mode": True,
        "max_depth_symbols": 10,
        "locked_symbols": [],
        "manual_symbols": [],
        "auto_promoted_symbols": [],
    }


def load_watchlist_state():
    try:
        if not os.path.exists(WATCHLIST_FILE):
            state = default_watchlist_state()
            with open(WATCHLIST_FILE, "w", encoding="utf-8") as f:
                json.dump(state, f, indent=2)
            return state

        with open(WATCHLIST_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)

        base = default_watchlist_state()
        base.update(state)
        return base

    except Exception as e:
        log_error(f"❌ watchlist load error: {e}")
        return default_watchlist_state()


def resolve_target_d30_keys():
    state = load_watchlist_state()

    max_depth = int(state.get("max_depth_symbols", 10) or 10)
    max_depth = max(1, min(max_depth, 50))

    auto_mode = bool(state.get("auto_mode", True))
    locked = state.get("locked_symbols", []) or []
    manual = state.get("manual_symbols", []) or []
    auto_promoted = state.get("auto_promoted_symbols", []) or []

    final_keys = []

    def add_item(item):
        key = key_for_symbol(item)
        if key and key not in final_keys:
            final_keys.append(key)

    for x in locked:
        add_item(x)

    for x in manual:
        add_item(x)

    if auto_mode:
        for x in auto_promoted:
            add_item(x)

    if not final_keys:
        final_keys = DEFAULT_D30_KEYS.copy()

    return final_keys[:max_depth]


# =========================
# PROTO DECODING
# =========================
def decode_feed(raw):
    msg = market_data_pb2.FeedResponse()
    msg.ParseFromString(raw)
    return msg


def get_market_ff(feed):
    try:
        if feed.HasField("fullFeed") and feed.fullFeed.HasField("marketFF"):
            return feed.fullFeed.marketFF
    except Exception:
        return None
    return None


def get_ltpc(feed):
    try:
        if feed.HasField("ltpc"):
            return feed.ltpc
    except Exception:
        pass

    ff = get_market_ff(feed)
    if ff:
        try:
            return ff.ltpc
        except Exception:
            return None

    return None


# =========================
# LTPC PARSE / WRITE
# =========================
LTPC_COLUMNS = [
    "instrument_key", "ts", "ltp", "ltq", "cp", "atp", "vtt", "tbq", "tsq"
]


def parse_ltpc_row(instrument_key, feed):
    try:
        ltpc = get_ltpc(feed)

        if ltpc is None:
            return None

        ff = get_market_ff(feed)

        ts = parse_ltt(getattr(ltpc, "ltt", None)).replace(tzinfo=None)

        atp = getattr(ff, "atp", 0.0) if ff else 0.0
        vtt = getattr(ff, "vtt", 0) if ff else 0
        tbq = getattr(ff, "tbq", 0) if ff else 0
        tsq = getattr(ff, "tsq", 0) if ff else 0

        return (
            instrument_key,
            ts,
            float(getattr(ltpc, "ltp", 0.0) or 0.0),
            int(getattr(ltpc, "ltq", 0) or 0),
            float(getattr(ltpc, "cp", 0.0) or 0.0),
            float(atp or 0.0),
            int(vtt or 0),
            int(tbq or 0),
            int(tsq or 0),
        )

    except Exception as e:
        log_error(f"❌ parse_ltpc_row error {instrument_key}: {e}")
        return None


def enqueue_ltpc(row):
    if row is None:
        return
    try:
        ltpc_queue.put_nowait(row)
    except Exception:
        try:
            ltpc_queue.get_nowait()
            ltpc_queue.put_nowait(row)
        except Exception:
            log_error("❌ LTPC queue full")


def ltpc_writer_loop():
    conn = None
    cur = None

    while RUNNING and conn is None:
        try:
            conn = get_conn()
            cur = conn.cursor()
        except Exception as e:
            log_error(f"❌ LTPC writer connect failed: {e}")
            time.sleep(3)

    if conn is None:
        return

    col_sql = ", ".join(LTPC_COLUMNS)
    update_sql = ", ".join(
        [f"{c}=EXCLUDED.{c}" for c in LTPC_COLUMNS if c != "instrument_key"]
    ) + ", updated_at=NOW()"

    sql = f"""
        INSERT INTO {SCHEMA}.{LTPC_TABLE} ({col_sql})
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET {update_sql}
    """

    batch = []
    last_flush = time.time()

    log_info("🧾 LTPC writer started")

    while RUNNING or not ltpc_queue.empty():
        try:
            batch.append(ltpc_queue.get(timeout=0.02))
        except Empty:
            pass

        now = time.time()

        if not (
            len(batch) >= BATCH_SIZE
            or (now - last_flush) >= FLUSH_INTERVAL
            or (not RUNNING and batch)
        ):
            continue

        if not batch:
            last_flush = now
            continue

        try:
            dedup = {row[0]: row for row in batch}
            rows = list(dedup.values())

            execute_values(cur, sql, rows, page_size=BATCH_SIZE)
            conn.commit()

            log_info(f"✅ LTPC_BATCH saved={len(rows)} raw={len(batch)} q={ltpc_queue.qsize()}")

        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            log_error(f"❌ LTPC writer error: {e}")

        batch.clear()
        last_flush = now

    try:
        cur.close()
        conn.close()
    except Exception:
        pass

    log_info("✅ LTPC writer stopped")


# =========================
# D30 PARSE / WRITE
# =========================
def build_d30_columns():
    cols = [
        "instrument_key", "ts",
        "ltp", "ltq", "cp", "atp", "vtt", "tbq", "tsq",
    ]

    for i in range(1, 31):
        cols.extend([f"bid_p{i}", f"bid_q{i}", f"ask_p{i}", f"ask_q{i}"])

    return cols


D30_COLUMNS = build_d30_columns()


def parse_d30_row(instrument_key, feed):
    try:
        ff = get_market_ff(feed)

        if ff is None:
            return None

        ltpc = ff.ltpc
        ts = parse_ltt(ltpc.ltt).replace(tzinfo=None)

        row = {
            "instrument_key": instrument_key,
            "ts": ts,
            "ltp": float(ltpc.ltp or 0.0),
            "ltq": int(ltpc.ltq or 0),
            "cp": float(ltpc.cp or 0.0),
            "atp": float(ff.atp or 0.0),
            "vtt": int(ff.vtt or 0),
            "tbq": int(ff.tbq or 0),
            "tsq": int(ff.tsq or 0),
        }

        quotes = ff.marketLevel.bidAskQuote

        for level in range(1, 31):
            idx = level - 1

            if idx < len(quotes):
                q = quotes[idx]
                row[f"bid_p{level}"] = float(q.bidP or 0.0)
                row[f"bid_q{level}"] = int(q.bidQ or 0)
                row[f"ask_p{level}"] = float(q.askP or 0.0)
                row[f"ask_q{level}"] = int(q.askQ or 0)
            else:
                row[f"bid_p{level}"] = 0.0
                row[f"bid_q{level}"] = 0
                row[f"ask_p{level}"] = 0.0
                row[f"ask_q{level}"] = 0

        return tuple(row[c] for c in D30_COLUMNS)

    except Exception as e:
        log_error(f"❌ parse_d30_row error {instrument_key}: {e}")
        return None


def enqueue_d30(row):
    if row is None:
        return
    try:
        d30_queue.put_nowait(row)
    except Exception:
        try:
            d30_queue.get_nowait()
            d30_queue.put_nowait(row)
        except Exception:
            log_error("❌ D30 queue full")


def d30_writer_loop():
    conn = None
    cur = None

    while RUNNING and conn is None:
        try:
            conn = get_conn()
            cur = conn.cursor()
        except Exception as e:
            log_error(f"❌ D30 writer connect failed: {e}")
            time.sleep(3)

    if conn is None:
        return

    col_sql = ", ".join(D30_COLUMNS)
    update_sql = ", ".join(
        [f"{c}=EXCLUDED.{c}" for c in D30_COLUMNS if c != "instrument_key"]
    ) + ", updated_at=NOW()"

    sql = f"""
        INSERT INTO {SCHEMA}.{D30_TABLE} ({col_sql})
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET {update_sql}
    """

    batch = []
    last_flush = time.time()

    log_info("🧾 D30 writer started")

    while RUNNING or not d30_queue.empty():
        try:
            batch.append(d30_queue.get(timeout=0.02))
        except Empty:
            pass

        now = time.time()

        if not (
            len(batch) >= BATCH_SIZE
            or (now - last_flush) >= FLUSH_INTERVAL
            or (not RUNNING and batch)
        ):
            continue

        if not batch:
            last_flush = now
            continue

        try:
            dedup = {row[0]: row for row in batch}
            rows = list(dedup.values())

            execute_values(cur, sql, rows, page_size=BATCH_SIZE)
            conn.commit()

            log_info(f"✅ D30_BATCH saved={len(rows)} raw={len(batch)} q={d30_queue.qsize()}")

        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            log_error(f"❌ D30 writer error: {e}")

        batch.clear()
        last_flush = now

    try:
        cur.close()
        conn.close()
    except Exception:
        pass

    log_info("✅ D30 writer stopped")


# =========================
# SUBSCRIPTIONS
# =========================
async def send_sub(ws, mode, method, keys):
    if not keys:
        return

    payload = {
        "guid": str(uuid.uuid4()),
        "method": method,
        "data": {
            "mode": mode,
            "instrumentKeys": keys,
        },
    }

    await ws.send(json.dumps(payload).encode("utf-8"))

    names = [symbol_for_key(k) for k in keys[:20]]
    more = "" if len(keys) <= 20 else f" ... +{len(keys)-20}"

    log_info(f"📡 {method.upper()} {len(keys)} {mode}: {names}{more}")


async def subscribe_ltpc_universe(ws):
    total = len(LTPC_UNIVERSE_KEYS)
    log_info(f"🌐 Subscribing LTPC universe={total}")

    for i in range(0, total, LTPC_CHUNK_SIZE):
        chunk = LTPC_UNIVERSE_KEYS[i:i + LTPC_CHUNK_SIZE]
        await send_sub(ws, LTPC_MODE, "sub", chunk)
        await asyncio.sleep(0.25)


async def sync_d30(ws, active_d30):
    target = set(resolve_target_d30_keys())

    add_keys = sorted(list(target - active_d30))
    drop_keys = sorted(list(active_d30 - target))

    if drop_keys:
        await send_sub(ws, D30_MODE, "unsub", drop_keys)

    if add_keys:
        await send_sub(ws, D30_MODE, "sub", add_keys)

    return target


# =========================
# WS LOOP
# =========================
async def ws_loop():
    token = load_token()
    ws_url = get_ws_url(token)

    active_d30 = set()
    last_d30_sync = 0

    async with websockets.connect(
        ws_url,
        additional_headers=[("Authorization", f"Bearer {token}")],
        ping_interval=20,
        ping_timeout=20,
        max_size=None,
        max_queue=None,
    ) as ws:

        log_info("🟢 Upstox hybrid WS connected")

        await subscribe_ltpc_universe(ws)

        active_d30 = await sync_d30(ws, active_d30)
        last_d30_sync = time.time()

        log_info(f"🎯 Active D30={len(active_d30)} {[symbol_for_key(k) for k in sorted(active_d30)]}")

        packet_count = 0
        ltpc_rows = 0
        d30_rows = 0

        while RUNNING:
            now = time.time()

            if now - last_d30_sync >= WATCHLIST_POLL_SECONDS:
                try:
                    new_d30 = await sync_d30(ws, active_d30)

                    if new_d30 != active_d30:
                        log_info(f"🔄 Active D30 updated={len(new_d30)} {[symbol_for_key(k) for k in sorted(new_d30)]}")

                    active_d30 = new_d30
                    last_d30_sync = now

                except Exception as e:
                    log_error(f"❌ D30 sync error: {e}")

            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=2.0)
            except asyncio.TimeoutError:
                continue

            if isinstance(raw, str):
                log_warn(f"TEXT FRAME: {raw[:200]}")
                continue

            packet_count += 1

            try:
                msg = decode_feed(raw)
            except Exception as e:
                log_error(f"❌ protobuf decode error: {e}")
                continue

            if not msg.feeds:
                continue

            for key, feed in msg.feeds.items():
                ltpc_row = parse_ltpc_row(key, feed)
                if ltpc_row:
                    enqueue_ltpc(ltpc_row)
                    ltpc_rows += 1

                if key in active_d30:
                    d30_row = parse_d30_row(key, feed)
                    if d30_row:
                        enqueue_d30(d30_row)
                        d30_rows += 1

            if packet_count % 100 == 0:
                log_info(
                    f"📊 packets={packet_count} ltpc={ltpc_rows} d30={d30_rows} "
                    f"q_ltpc={ltpc_queue.qsize()} q_d30={d30_queue.qsize()}"
                )


async def main_loop():
    delay = 1

    while RUNNING:
        try:
            await ws_loop()
            delay = 1

        except asyncio.CancelledError:
            break

        except Exception as e:
            log_error(f"⚠️ WS loop error: {e}")

        if RUNNING:
            sleep_for = min(delay, 30) + random.uniform(0, 1.5)
            log_warn(f"🔁 Reconnecting in {sleep_for:.1f}s")
            await asyncio.sleep(sleep_for)
            delay = min(delay * 2, 30)


def main():
    global RUNNING

    log_info("🔥 STARTING UPSTOX HYBRID WS ENGINE")
    log_info(f"🌐 LTPC universe={len(LTPC_UNIVERSE_KEYS)}")
    log_info(f"🎯 Dynamic D30 watchlist={WATCHLIST_FILE}")

    setup_db()

    ltpc_writer = threading.Thread(target=ltpc_writer_loop, daemon=False)
    d30_writer = threading.Thread(target=d30_writer_loop, daemon=False)

    ltpc_writer.start()
    d30_writer.start()

    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        RUNNING = False

    RUNNING = False

    try:
        ltpc_writer.join(timeout=5)
        d30_writer.join(timeout=5)
    except Exception:
        pass

    log_info("✅ Upstox hybrid WS engine stopped cleanly")


if __name__ == "__main__":
    main()
