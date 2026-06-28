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
TABLE = "orderbook_depth_30"

IST = ZoneInfo("Asia/Kolkata")
RUNNING = True

QUEUE_MAX = 100000
BATCH_SIZE = 500
FLUSH_INTERVAL = 0.10

SUBSCRIBE_MODE = "full_d30"
WATCHLIST_POLL_SECONDS = 10

DEFAULT_INSTRUMENT_KEYS = [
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

depth_queue = Queue(maxsize=QUEUE_MAX)


# =========================
# LOGGING
# =========================
LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "upstox_orderflow_ws_engine.log")

logger = logging.getLogger("UPSTOX_ORDERFLOW")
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
# TOKEN / WS AUTH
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
# DB
# =========================
def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


# =========================
# SYMBOL MAPPING
# =========================
def load_symbol_maps():
    df = pd.read_csv(MAPPING_FILE)

    df = df[["instrument_key", "trading_symbol"]].dropna().drop_duplicates()

    key_to_symbol = dict(zip(df["instrument_key"], df["trading_symbol"]))
    symbol_to_key = dict(zip(df["trading_symbol"], df["instrument_key"]))

    return key_to_symbol, symbol_to_key


KEY_TO_SYMBOL, SYMBOL_TO_KEY = load_symbol_maps()


def symbol_for_key(instrument_key):
    return KEY_TO_SYMBOL.get(instrument_key, instrument_key)


def key_for_symbol(symbol_or_key):
    if not symbol_or_key:
        return None

    text = str(symbol_or_key).strip().upper()

    if text.startswith("NSE_EQ|"):
        return text

    return SYMBOL_TO_KEY.get(text)


# =========================
# WATCHLIST LOGIC
# =========================
def default_watchlist_state():
    return {
        "auto_mode": True,
        "max_depth_symbols": 10,
        "locked_symbols": [],
        "manual_symbols": [],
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


def load_top_fusion_symbols(limit=50):
    try:
        conn = get_conn()
        q = f"""
            SELECT instrument_key
            FROM {SCHEMA}.orderflow_fusion_signals
            ORDER BY ABS(final_score) DESC
            LIMIT {int(limit)}
        """
        df = pd.read_sql(q, conn)
        conn.close()

        if df.empty:
            return []

        symbols = []
        for key in df["instrument_key"].tolist():
            symbols.append(symbol_for_key(key))

        return symbols

    except Exception as e:
        log_warn(f"⚠️ fusion fallback unavailable: {e}")
        return []


def resolve_target_instrument_keys():
    """
    Target D30 set =
        locked_symbols
        + manual_symbols
        + top fusion symbols if auto_mode enabled
    capped by max_depth_symbols.
    """

    state = load_watchlist_state()

    auto_mode = bool(state.get("auto_mode", True))
    max_depth = int(state.get("max_depth_symbols", 10) or 10)
    max_depth = max(1, min(max_depth, 50))

    locked_symbols = state.get("locked_symbols", []) or []
    manual_symbols = state.get("manual_symbols", []) or []

    final_symbols = []

    def add_symbol(sym):
        if sym and sym not in final_symbols:
            final_symbols.append(sym)

    for sym in locked_symbols:
        add_symbol(str(sym).upper())

    for sym in manual_symbols:
        add_symbol(str(sym).upper())

    if auto_mode:
        for sym in load_top_fusion_symbols(limit=50):
            add_symbol(str(sym).upper())

    resolved_keys = []
    for sym in final_symbols:
        key = key_for_symbol(sym)
        if key and key not in resolved_keys:
            resolved_keys.append(key)

    if not resolved_keys:
        resolved_keys = DEFAULT_INSTRUMENT_KEYS.copy()

    return resolved_keys[:max_depth]


# =========================
# DB WRITER
# =========================
def build_columns():
    cols = [
        "instrument_key", "ts",
        "ltp", "ltq", "cp", "atp", "vtt", "tbq", "tsq",
    ]

    for i in range(1, 31):
        cols.extend([
            f"bid_p{i}", f"bid_q{i}", f"ask_p{i}", f"ask_q{i}"
        ])

    return cols


COLUMNS = build_columns()


def parse_d30_row(instrument_key, feed):
    try:
        if not feed.HasField("fullFeed"):
            return None

        if not feed.fullFeed.HasField("marketFF"):
            return None

        ff = feed.fullFeed.marketFF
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

        return tuple(row[c] for c in COLUMNS)

    except Exception as e:
        log_error(f"❌ parse_d30_row error {instrument_key}: {e}")
        return None


def decode_feed(raw):
    msg = market_data_pb2.FeedResponse()
    msg.ParseFromString(raw)
    return msg


def enqueue_row(row):
    if row is None:
        return

    try:
        depth_queue.put_nowait(row)
    except Exception:
        try:
            depth_queue.get_nowait()
            depth_queue.put_nowait(row)
            log_warn("⚠️ depth_queue full: dropped oldest row")
        except Exception:
            log_error("❌ depth_queue full: failed to enqueue")


def writer_loop():
    conn = None
    cur = None

    while RUNNING and conn is None:
        try:
            conn = get_conn()
            cur = conn.cursor()
        except Exception as e:
            log_error(f"❌ DB writer connect failed: {e}")
            time.sleep(3)

    if conn is None:
        return

    batch = []
    last_flush = time.time()

    col_sql = ", ".join(COLUMNS)
    update_sql = ", ".join(
        [f"{c}=EXCLUDED.{c}" for c in COLUMNS if c != "instrument_key"]
    ) + ", updated_at=NOW()"

    sql = f"""
        INSERT INTO {SCHEMA}.{TABLE} ({col_sql})
        VALUES %s
        ON CONFLICT (instrument_key)
        DO UPDATE SET {update_sql}
    """

    log_info("🧾 Orderflow DB writer started")

    while RUNNING or not depth_queue.empty():
        try:
            batch.append(depth_queue.get(timeout=0.02))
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
            dedup = {}
            for row in batch:
                dedup[row[0]] = row

            rows = list(dedup.values())

            execute_values(
                cur,
                sql,
                rows,
                page_size=BATCH_SIZE,
            )

            conn.commit()

            log_info(
                f"✅ DEPTH30_BATCH saved={len(rows)} raw={len(batch)} q={depth_queue.qsize()}"
            )

        except Exception as e:
            try:
                conn.rollback()
            except Exception:
                pass
            log_error(f"❌ DB writer error: {e}")

        batch.clear()
        last_flush = now

    try:
        cur.close()
        conn.close()
    except Exception:
        pass

    log_info("✅ DB writer stopped")


# =========================
# WS SUBSCRIPTION MANAGER
# =========================
async def send_subscription(ws, method, instrument_keys):
    if not instrument_keys:
        return

    payload = {
        "guid": str(uuid.uuid4()),
        "method": method,
        "data": {
            "mode": SUBSCRIBE_MODE,
            "instrumentKeys": instrument_keys,
        },
    }

    await ws.send(json.dumps(payload).encode("utf-8"))

    names = [symbol_for_key(k) for k in instrument_keys]
    log_info(f"📡 {method.upper()} {len(instrument_keys)} {SUBSCRIBE_MODE}: {names}")


async def sync_subscriptions(ws, active_keys):
    target_keys = set(resolve_target_instrument_keys())

    add_keys = sorted(list(target_keys - active_keys))
    drop_keys = sorted(list(active_keys - target_keys))

    if drop_keys:
        await send_subscription(ws, "unsub", drop_keys)

    if add_keys:
        await send_subscription(ws, "sub", add_keys)

    return target_keys


# =========================
# WEBSOCKET LOOP
# =========================
async def ws_loop():
    token = load_token()
    ws_url = get_ws_url(token)

    active_keys = set()
    last_sync = 0

    async with websockets.connect(
        ws_url,
        additional_headers=[("Authorization", f"Bearer {token}")],
        ping_interval=20,
        ping_timeout=20,
        max_size=None,
        max_queue=None,
    ) as ws:

        log_info("🟢 Upstox full_d30 WS connected")

        active_keys = await sync_subscriptions(ws, active_keys)
        last_sync = time.time()

        log_info(
            f"🎯 Active D30 symbols={len(active_keys)} "
            f"{[symbol_for_key(k) for k in sorted(active_keys)]}"
        )

        packet_count = 0
        row_count = 0

        while RUNNING:
            now = time.time()

            if now - last_sync >= WATCHLIST_POLL_SECONDS:
                try:
                    new_keys = await sync_subscriptions(ws, active_keys)

                    if new_keys != active_keys:
                        log_info(
                            f"🔄 Active D30 updated={len(new_keys)} "
                            f"{[symbol_for_key(k) for k in sorted(new_keys)]}"
                        )

                    active_keys = new_keys
                    last_sync = now

                except Exception as e:
                    log_error(f"❌ subscription sync error: {e}")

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

            for instrument_key, feed in msg.feeds.items():
                if instrument_key not in active_keys:
                    continue

                row = parse_d30_row(instrument_key, feed)

                if row:
                    enqueue_row(row)
                    row_count += 1

            if packet_count % 100 == 0:
                log_info(
                    f"📊 packets={packet_count} rows={row_count} q={depth_queue.qsize()}"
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

    log_info("🔥 STARTING UPSTOX ORDERFLOW DEPTH30 ENGINE")
    log_info(f"🎯 Dynamic mode={SUBSCRIBE_MODE} watchlist={WATCHLIST_FILE}")

    writer = threading.Thread(target=writer_loop, daemon=False)
    writer.start()

    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        RUNNING = False

    RUNNING = False

    try:
        writer.join(timeout=5)
    except Exception:
        pass

    log_info("✅ Upstox orderflow engine stopped cleanly")


if __name__ == "__main__":
    main()
