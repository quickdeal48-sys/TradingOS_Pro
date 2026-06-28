# -*- coding: utf-8 -*-

import os
import sys
import json
import time
import uuid
import signal
import asyncio
import logging
import threading
from queue import Queue, Empty, Full
from pathlib import Path
from datetime import datetime, timezone, time as dtime
from zoneinfo import ZoneInfo
from logging.handlers import RotatingFileHandler

import requests
import websockets
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from google.protobuf.json_format import MessageToDict

# =========================================================
# PATHS
# =========================================================

PROJECT_ROOT = Path("/mnt/e/Trading/TradingOS_Pro")
PROTO_DIR = Path("/mnt/d/Trading/scripts/intraday")
sys.path.append(str(PROTO_DIR))

import MarketDataFeed_pb2 as market_data_pb2

TOKEN_PATH = os.getenv("UPSTOX_TOKEN_PATH", "/mnt/d/Trading/UpstoxToken/token.json")
UNIVERSE_CSV = os.getenv("UPSTOX_UNIVERSE_CSV", "/mnt/e/Trading/Config/nse_cash_equity_only.csv")

WS_AUTH_URL = "https://api.upstox.com/v3/feed/market-data-feed/authorize"

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"

# =========================================================
# CONFIG
# =========================================================

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN = dtime(9, 15)
MARKET_CLOSE = dtime(15, 30)

MODE = os.getenv("UPSTOX_WS_MODE", "full")

BOOTSTRAP_SECONDS = int(os.getenv("UPSTOX_BOOTSTRAP_SECONDS", "600"))
DYNAMIC_TOP_N = int(os.getenv("UPSTOX_DYNAMIC_TOP_N", "300"))
DYNAMIC_MIN_KEYS = int(os.getenv("UPSTOX_DYNAMIC_MIN_KEYS", "100"))

PING_INTERVAL = 20
PING_TIMEOUT = 20
RECONNECT_SLEEP = 10
RESUBSCRIBE_CHECK_SECONDS = 300

SUBSCRIBE_CHUNK_SIZE = 100
SUBSCRIBE_SLEEP = 0.75

QUOTE_BATCH_SIZE = 500
QUOTE_FLUSH_INTERVAL = 0.5
CANDLE_BATCH_SIZE = 500
CANDLE_FLUSH_INTERVAL = 2.0

RUNNING = True
quote_queue = Queue(maxsize=200000)
candle_queue = Queue(maxsize=100000)

candles = {}
candles_lock = threading.Lock()

CURRENT_PHASE = "BOOTSTRAP"
BOOTSTRAP_STARTED_AT = None

# =========================================================
# LOGGING
# =========================================================

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(LOG_DIR, "upstox_ws_engine.log")

logger = logging.getLogger("UPSTOX_WS")
logger.setLevel(logging.INFO)

handler = RotatingFileHandler(LOG_FILE, maxBytes=50 * 1024 * 1024, backupCount=5)
handler.setFormatter(logging.Formatter("%(asctime)s | %(levelname)s | %(message)s"))

if not logger.handlers:
    logger.addHandler(handler)


def log_info(msg):
    logger.info(msg)


def log_warning(msg):
    logger.warning(msg)


def log_error(msg):
    logger.error(msg)


class ReconnectNeeded(Exception):
    pass


# =========================================================
# SIGNALS
# =========================================================

def stop_signal(sig, frame):
    global RUNNING
    print("\n🛑 Stop signal received")
    RUNNING = False
    log_info("Stop signal received")


signal.signal(signal.SIGINT, stop_signal)
signal.signal(signal.SIGTERM, stop_signal)


# =========================================================
# HELPERS
# =========================================================

def now_ist():
    return datetime.now(IST)


def is_market_hours(ts):
    local = ts.astimezone(IST) if ts.tzinfo else ts.replace(tzinfo=IST)
    return local.date() == now_ist().date() and MARKET_OPEN <= local.time() <= MARKET_CLOSE


def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


def load_token():
    with open(TOKEN_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    token = data.get("access_token") or data.get("accessToken") or data.get("token")

    if not token:
        raise RuntimeError(f"No access_token found in {TOKEN_PATH}")

    return token


def get_ws_url(token):
    headers = {"Authorization": f"Bearer {token}"}
    r = requests.get(WS_AUTH_URL, headers=headers, timeout=20)
    r.raise_for_status()
    return r.json()["data"]["authorized_redirect_uri"]

def market_is_open_now():
    now = now_ist()

    if now.weekday() >= 5:
        return False

    return MARKET_OPEN <= now.time() <= MARKET_CLOSE


# =========================================================
# DB SETUP
# =========================================================

def setup_db():
    conn = get_conn()
    cur = conn.cursor()

    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.ohlc_1m (
            instrument_key TEXT NOT NULL,
            ts TIMESTAMP NOT NULL,
            open NUMERIC,
            high NUMERIC,
            low NUMERIC,
            close NUMERIC,
            volume NUMERIC,
            PRIMARY KEY (instrument_key, ts)
        );
    """)

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.dhan_quote_state (
            instrument_key TEXT PRIMARY KEY,
            security_id TEXT,
            last_ts TIMESTAMP,
            ltp NUMERIC,
            ltq NUMERIC,
            atp NUMERIC,
            volume NUMERIC,
            total_sell_qty NUMERIC,
            total_buy_qty NUMERIC,
            day_open NUMERIC,
            day_close NUMERIC,
            day_high NUMERIC,
            day_low NUMERIC,
            source TEXT,
            updated_at TIMESTAMP DEFAULT NOW()
        );
    """)

    cur.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_{SCHEMA}_ohlc_1m_ts
        ON {SCHEMA}.ohlc_1m (ts);
    """)

    cur.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_{SCHEMA}_dhan_quote_state_last_ts
        ON {SCHEMA}.dhan_quote_state (last_ts);
    """)

    conn.commit()
    cur.close()
    conn.close()

    print("✅ DB tables ready")
    log_info("DB tables ready")


# =========================================================
# UNIVERSE
# =========================================================

def load_all_universe():
    df = pd.read_csv(UNIVERSE_CSV)
    df.columns = df.columns.str.strip().str.lower()

    if "instrument_key" not in df.columns:
        raise RuntimeError(f"instrument_key missing in {UNIVERSE_CSV}. Columns={list(df.columns)}")

    if "symbol" not in df.columns:
        df["symbol"] = df["instrument_key"]

    df["instrument_key"] = df["instrument_key"].astype(str).str.strip()
    df["symbol"] = df["symbol"].astype(str).str.strip()

    df = df[df["instrument_key"].str.startswith("NSE_EQ|")]
    df = df.drop_duplicates(subset=["instrument_key"])

    keys = df["instrument_key"].tolist()
    key_to_symbol = dict(zip(df["instrument_key"], df["symbol"]))

    print(f"✅ BOOTSTRAP universe loaded: {len(keys)} instruments")
    log_info(f"Bootstrap universe loaded={len(keys)} file={UNIVERSE_CSV}")

    if not keys:
        raise RuntimeError("No NSE_EQ instruments loaded from CSV")

    return keys, key_to_symbol


def load_ranked_universe():
    """
    Load ranked universe from signal_scores.
    Maps DHAN numeric security IDs -> symbol -> Upstox instrument_key.
    """

    conn = get_conn()
    cur = conn.cursor()

    query = f"""
        SELECT instrument_key
        FROM {SCHEMA}.signal_scores
        WHERE ts = (
            SELECT MAX(ts)
            FROM {SCHEMA}.signal_scores
        )
        ORDER BY rank ASC NULLS LAST
        LIMIT %s
    """

    try:
        cur.execute(query, (DYNAMIC_TOP_N,))
        ranked_rows = cur.fetchall()

    except Exception as e:
        print(f"⚠️ Ranking query failed: {e}")
        log_warning(f"Ranking query failed: {e}")
        ranked_rows = []

    finally:
        cur.close()
        conn.close()

    if not ranked_rows:
        print("⚠️ No ranked rows found")
        return [], {}

    # -----------------------------------------
    # LOAD UPSTOX UNIVERSE
    # -----------------------------------------
    up_df = pd.read_csv(UNIVERSE_CSV)
    up_df.columns = [c.strip().lower() for c in up_df.columns]

    up_df["instrument_key"] = up_df["instrument_key"].astype(str).str.strip()
    up_df["trading_symbol"] = up_df["trading_symbol"].astype(str).str.strip().str.upper()

    symbol_to_upstox = dict(zip(up_df["trading_symbol"], up_df["instrument_key"]))

    # -----------------------------------------
    # LOAD DHAN MASTER
    # CHANGE PATH IF NEEDED
    # -----------------------------------------
    DHAN_MASTER = "/mnt/e/Trading/Config/FINAL_DHAN_READY_CLEAN.csv"

    dh_df = pd.read_csv(DHAN_MASTER)
    dh_df.columns = [c.strip().lower() for c in dh_df.columns]

    # detect columns
    security_col = None
    symbol_col = None

    for c in dh_df.columns:
        if c in ["security_id", "securityid", "exchange_token"]:
            security_col = c

        if c in ["symbol", "trading_symbol", "tradingsymbol"]:
            symbol_col = c

    if security_col is None or symbol_col is None:
        print(f"⚠️ DHAN master columns invalid: {list(dh_df.columns)}")
        return [], {}

    dh_df[security_col] = dh_df[security_col].astype(str).str.strip()
    dh_df[symbol_col] = dh_df[symbol_col].astype(str).str.strip().str.upper()

    security_to_symbol = dict(zip(dh_df[security_col], dh_df[symbol_col]))

    mapped_keys = []

    for row in ranked_rows:
        raw = str(row[0]).strip()

        if raw.startswith("NSE_EQ|"):
            mapped_keys.append(raw)
            continue

        if raw.startswith("DHAN|"):
            security_id = raw.split("|", 1)[1].strip()

            symbol = security_to_symbol.get(security_id)

            if symbol:
                up_key = symbol_to_upstox.get(symbol)

                if up_key:
                    mapped_keys.append(up_key)

    mapped_keys = list(dict.fromkeys(mapped_keys))

    if not mapped_keys:
        print("⚠️ No ranked rows mapped to Upstox keys")
        return [], {}

    key_to_symbol = {k: k for k in mapped_keys}

    print(f"✅ Ranked dynamic universe loaded: {len(mapped_keys)} instruments")
    log_info(f"Ranked dynamic universe loaded={len(mapped_keys)}")

    return mapped_keys, key_to_symbol


def choose_subscription_universe():
    global CURRENT_PHASE, BOOTSTRAP_STARTED_AT

    if BOOTSTRAP_STARTED_AT is None:
        BOOTSTRAP_STARTED_AT = time.time()

    elapsed = time.time() - BOOTSTRAP_STARTED_AT

    if elapsed < BOOTSTRAP_SECONDS:
        CURRENT_PHASE = "BOOTSTRAP"
        keys, key_to_symbol = load_all_universe()
        print(f"🚀 PHASE: BOOTSTRAP FULL MARKET for {BOOTSTRAP_SECONDS}s")
        return keys, key_to_symbol

    ranked_keys, ranked_symbols = load_ranked_universe()

    if len(ranked_keys) >= DYNAMIC_MIN_KEYS:
        CURRENT_PHASE = "DYNAMIC_TOP"
        print(f"🎯 PHASE: DYNAMIC TOP {len(ranked_keys)}")
        return ranked_keys, ranked_symbols

    CURRENT_PHASE = "BOOTSTRAP_EXTENDED"
    keys, key_to_symbol = load_all_universe()
    print(
        f"⚠️ Ranking not ready ({len(ranked_keys)} keys). "
        f"Continuing BOOTSTRAP full universe."
    )
    return keys, key_to_symbol


# =========================================================
# DECODE / FULL FEED EXTRACTION
# =========================================================

def decode_msg(raw):
    msg = market_data_pb2.FeedResponse()
    msg.ParseFromString(raw)
    return MessageToDict(msg, preserving_proto_field_name=True)


def get_nested(d, path):
    cur = d

    for p in path:
        if not isinstance(cur, dict):
            return None

        cur = cur.get(p)

        if cur is None:
            return None

    return cur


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


def minute_floor(ts):
    return ts.astimezone(IST).replace(second=0, microsecond=0)


def extract_ohlc_from_payload(payload):
    ltpc_paths = [
        ["ltpc"],
        ["full_feed", "market_ff", "ltpc"],
        ["fullFeed", "marketFF", "ltpc"],
        ["full_feed", "index_ff", "ltpc"],
        ["fullFeed", "indexFF", "ltpc"],
    ]

    ltpc = None

    for path in ltpc_paths:
        ltpc = get_nested(payload, path)
        if isinstance(ltpc, dict):
            break

    if not isinstance(ltpc, dict):
        return None

    ltp = ltpc.get("ltp")
    ltt = ltpc.get("ltt") or ltpc.get("ltTs") or ltpc.get("lt_ts")
    close_price = ltpc.get("cp") or ltpc.get("close")

    if ltp is None:
        return None

    full_feed = payload.get("full_feed") or payload.get("fullFeed") or {}
    market_ff = full_feed.get("market_ff") or full_feed.get("marketFF") or {}

    feed_details = (
        market_ff.get("e_feed_details")
        or market_ff.get("eFeedDetails")
        or market_ff.get("feed_details")
        or market_ff.get("feedDetails")
        or {}
    )

    atp = feed_details.get("atp")
    total_buy_qty = feed_details.get("tbq")
    total_sell_qty = feed_details.get("tsq")

    cumulative_volume = (
        feed_details.get("vtt")
        or feed_details.get("volume")
        or feed_details.get("vol")
    )

    day_open = None
    day_high = None
    day_low = None
    day_close = close_price
    interval_volume = None

    market_ohlc = market_ff.get("market_ohlc") or market_ff.get("marketOHLC") or {}
    ohlc_list = market_ohlc.get("ohlc") or []

    if isinstance(ohlc_list, list):
        selected = None

        for item in ohlc_list:
            interval = str(item.get("interval", "")).lower()
            if interval in ["i1", "1m", "1minute", "1_minute"]:
                selected = item
                break

        if selected is None and ohlc_list:
            selected = ohlc_list[-1]

        if isinstance(selected, dict):
            day_open = selected.get("open") or selected.get("o")
            day_high = selected.get("high") or selected.get("h")
            day_low = selected.get("low") or selected.get("l")
            day_close = selected.get("close") or selected.get("c") or day_close
            interval_volume = selected.get("volume") or selected.get("vol") or selected.get("v")

    return {
        "ltp": float(ltp),
        "ltt": ltt,
        "close_price": float(close_price) if close_price is not None else None,
        "atp": float(atp) if atp is not None else None,
        "cumulative_volume": float(cumulative_volume) if cumulative_volume is not None else None,
        "interval_volume": float(interval_volume) if interval_volume is not None else None,
        "total_buy_qty": float(total_buy_qty) if total_buy_qty is not None else None,
        "total_sell_qty": float(total_sell_qty) if total_sell_qty is not None else None,
        "day_open": float(day_open) if day_open is not None else None,
        "day_high": float(day_high) if day_high is not None else None,
        "day_low": float(day_low) if day_low is not None else None,
        "day_close": float(day_close) if day_close is not None else None,
    }


# =========================================================
# QUEUE PRODUCERS
# =========================================================

def queue_quote(key, symbol, data):
    ts = parse_ltt(data.get("ltt"))

    row = (
        key,
        symbol,
        ts.replace(tzinfo=None),
        data.get("ltp"),
        None,
        data.get("atp"),
        data.get("cumulative_volume") or data.get("interval_volume"),
        data.get("total_sell_qty"),
        data.get("total_buy_qty"),
        data.get("day_open"),
        data.get("day_close"),
        data.get("day_high"),
        data.get("day_low"),
        "upstox_ws_full",
    )

    try:
        quote_queue.put_nowait(row)
    except Full:
        log_warning("quote_queue full; dropping quote")


def update_candle(key, data):
    ltp = data.get("ltp")
    ltt = data.get("ltt")

    if ltp is None:
        return

    ts = parse_ltt(ltt)

    if not is_market_hours(ts):
        return

    mts = minute_floor(ts)

    cumulative_volume = data.get("cumulative_volume")
    interval_volume = data.get("interval_volume")

    with candles_lock:
        if key not in candles:
            candles[key] = {
                "ts": mts,
                "open": float(ltp),
                "high": float(ltp),
                "low": float(ltp),
                "close": float(ltp),
                "volume": float(interval_volume or 0),
                "last_cum_volume": float(cumulative_volume) if cumulative_volume is not None else None,
            }
            return

        c = candles[key]

        if c["ts"] != mts:
            try:
                candle_queue.put_nowait((
                    key,
                    c["ts"].replace(tzinfo=None),
                    c["open"],
                    c["high"],
                    c["low"],
                    c["close"],
                    c["volume"],
                ))
            except Full:
                log_warning("candle_queue full; dropping candle")

            candles[key] = {
                "ts": mts,
                "open": float(ltp),
                "high": float(ltp),
                "low": float(ltp),
                "close": float(ltp),
                "volume": float(interval_volume or 0),
                "last_cum_volume": float(cumulative_volume) if cumulative_volume is not None else None,
            }
            return

        c["high"] = max(float(c["high"]), float(ltp))
        c["low"] = min(float(c["low"]), float(ltp))
        c["close"] = float(ltp)

        if cumulative_volume is not None:
            new_cum = float(cumulative_volume)

            if c["last_cum_volume"] is not None and new_cum >= c["last_cum_volume"]:
                c["volume"] += new_cum - c["last_cum_volume"]

            c["last_cum_volume"] = new_cum

        elif interval_volume is not None:
            c["volume"] = max(float(c["volume"]), float(interval_volume))


# =========================================================
# DB WRITERS
# =========================================================

def quote_writer():
    conn = get_conn()
    cur = conn.cursor()
    batch = []
    last_flush = time.time()

    while RUNNING or not quote_queue.empty():
        try:
            batch.append(quote_queue.get(timeout=0.1))
        except Empty:
            pass

        now = time.time()

        if not (
            len(batch) >= QUOTE_BATCH_SIZE
            or (now - last_flush) >= QUOTE_FLUSH_INTERVAL
            or (not RUNNING and batch)
        ):
            continue

        try:
            dedup = {}
            for row in batch:
                dedup[row[0]] = row

            rows = list(dedup.values())

            if rows:
                execute_values(
                    cur,
                    f"""
                    INSERT INTO {SCHEMA}.dhan_quote_state (
                        instrument_key,
                        security_id,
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
                        source
                    )
                    VALUES %s
                    ON CONFLICT (instrument_key)
                    DO UPDATE SET
                        security_id = EXCLUDED.security_id,
                        last_ts = EXCLUDED.last_ts,
                        ltp = EXCLUDED.ltp,
                        atp = EXCLUDED.atp,
                        volume = EXCLUDED.volume,
                        total_sell_qty = EXCLUDED.total_sell_qty,
                        total_buy_qty = EXCLUDED.total_buy_qty,
                        day_open = EXCLUDED.day_open,
                        day_close = EXCLUDED.day_close,
                        day_high = EXCLUDED.day_high,
                        day_low = EXCLUDED.day_low,
                        source = EXCLUDED.source,
                        updated_at = NOW()
                    """,
                    rows,
                    page_size=QUOTE_BATCH_SIZE,
                )

                conn.commit()

        except Exception as e:
            conn.rollback()
            print("❌ Quote DB error:", e)
            log_error(f"Quote DB error: {e}")

        batch.clear()
        last_flush = now

    cur.close()
    conn.close()


def candle_writer():
    conn = get_conn()
    cur = conn.cursor()
    batch = []
    last_flush = time.time()

    while RUNNING or not candle_queue.empty():
        try:
            batch.append(candle_queue.get(timeout=0.2))
        except Empty:
            pass

        now = time.time()

        if not (
            len(batch) >= CANDLE_BATCH_SIZE
            or (now - last_flush) >= CANDLE_FLUSH_INTERVAL
            or (not RUNNING and batch)
        ):
            continue

        try:
            dedup = {}

            for row in batch:
                key = (row[0], row[1])

                if key not in dedup:
                    dedup[key] = list(row)
                else:
                    x = dedup[key]
                    x[3] = max(float(x[3]), float(row[3]))
                    x[4] = min(float(x[4]), float(row[4]))
                    x[5] = row[5]
                    x[6] = max(float(x[6] or 0), float(row[6] or 0))

            rows = [tuple(v) for v in dedup.values()]

            if rows:
                execute_values(
                    cur,
                    f"""
                    INSERT INTO {SCHEMA}.ohlc_1m (
                        instrument_key,
                        ts,
                        open,
                        high,
                        low,
                        close,
                        volume
                    )
                    VALUES %s
                    ON CONFLICT (instrument_key, ts)
                    DO UPDATE SET
                        high = GREATEST({SCHEMA}.ohlc_1m.high, EXCLUDED.high),
                        low = LEAST({SCHEMA}.ohlc_1m.low, EXCLUDED.low),
                        close = EXCLUDED.close,
                        volume = GREATEST({SCHEMA}.ohlc_1m.volume, EXCLUDED.volume)
                    """,
                    rows,
                    page_size=CANDLE_BATCH_SIZE,
                )

                conn.commit()

        except Exception as e:
            conn.rollback()
            print("❌ Candle DB error:", e)
            log_error(f"Candle DB error: {e}")

        batch.clear()
        last_flush = now

    cur.close()
    conn.close()


def flush_open_candles():
    print("🧹 Flushing open candles")

    with candles_lock:
        for key, c in list(candles.items()):
            try:
                candle_queue.put_nowait((
                    key,
                    c["ts"].replace(tzinfo=None),
                    c["open"],
                    c["high"],
                    c["low"],
                    c["close"],
                    c["volume"],
                ))
            except Full:
                log_warning("candle_queue full during final flush")


# =========================================================
# WEBSOCKET
# =========================================================

async def subscribe_chunks(ws, keys):
    chunk_list = [
        keys[i:i + SUBSCRIBE_CHUNK_SIZE]
        for i in range(0, len(keys), SUBSCRIBE_CHUNK_SIZE)
    ]

    print(f"📦 Total subscribe chunks: {len(chunk_list)}")
    log_info(f"Total subscribe chunks={len(chunk_list)}")

    total = 0

    for idx, chunk in enumerate(chunk_list, start=1):
        payload = {
            "guid": str(uuid.uuid4()),
            "method": "sub",
            "data": {
                "mode": MODE,
                "instrumentKeys": chunk,
            },
        }

        await ws.send(json.dumps(payload).encode("utf-8"))

        total += len(chunk)

        msg = f"📤 Sent chunk {idx}/{len(chunk_list)} → {len(chunk)} instruments"
        print(msg)
        log_info(msg)

        await asyncio.sleep(SUBSCRIBE_SLEEP)

    print(f"✅ ALL {total} INSTRUMENTS SUBSCRIBED")
    log_info(f"ALL instruments subscribed={total}")


async def ws_loop():
    token = load_token()
    keys, key_to_symbol = choose_subscription_universe()

    if not keys:
        raise RuntimeError("No instruments available for subscription")

    ws_url = get_ws_url(token)

    print(f"🚀 Connecting Upstox WS | PHASE={CURRENT_PHASE} | MODE={MODE}")
    log_info(f"Connecting Upstox WS phase={CURRENT_PHASE} mode={MODE}")

    async with websockets.connect(
        ws_url,
        ping_interval=PING_INTERVAL,
        ping_timeout=PING_TIMEOUT,
        max_size=None,
        max_queue=None,
    ) as ws:
        print("✅ Upstox WS connected")
        log_info("Upstox WS connected")

        await subscribe_chunks(ws, keys)

        active_set = set(keys)
        last_check = time.time()
        tick_count = 0

        while RUNNING:
            if not market_is_open_now():
                print("⏸ Market closed — disconnecting Upstox WS cleanly")
                log_info("Market closed; disconnecting WS")
                raise ReconnectNeeded()

            if time.time() - last_check >= RESUBSCRIBE_CHECK_SECONDS:
                new_keys, _ = choose_subscription_universe()
                new_set = set(new_keys)

                if new_set and new_set != active_set:
                    print("🔁 Subscription universe changed → reconnecting")
                    log_info("Subscription universe changed; reconnecting")
                    raise ReconnectNeeded()

                last_check = time.time()

            try:
                raw = await asyncio.wait_for(ws.recv(), timeout=5)
            except asyncio.TimeoutError:
                continue

            if not isinstance(raw, bytes):
                continue

            try:
                msg = decode_msg(raw)
            except Exception:
                continue

            feeds = msg.get("feeds", {})

            if not feeds:
                continue

            for key, val in feeds.items():
                data = extract_ohlc_from_payload(val)

                if not data:
                    continue

                symbol = key_to_symbol.get(key, key)

                queue_quote(key, symbol, data)
                update_candle(key, data)

                tick_count += 1

            if tick_count and tick_count % 5000 == 0:
                line = (
                    f"📊 UPSTOX ticks={tick_count:,} "
                    f"phase={CURRENT_PHASE} "
                    f"quote_q={quote_queue.qsize()} "
                    f"candle_q={candle_queue.qsize()}"
                )
                print(line)
                log_info(line)


# =========================================================
# MAIN
# =========================================================

def run():
    global RUNNING

    setup_db()

    qt = threading.Thread(target=quote_writer, daemon=False)
    ct = threading.Thread(target=candle_writer, daemon=False)

    qt.start()
    ct.start()

    while RUNNING:
        if not market_is_open_now():
            print(f"⏸ Market closed ({now_ist().strftime('%Y-%m-%d %H:%M:%S IST')}) — WS sleeping 300s")
            time.sleep(300)
            continue

        try:
            asyncio.run(ws_loop())

        except KeyboardInterrupt:
            RUNNING = False
            break

        except ReconnectNeeded:
            print(f"🔁 Reconnecting in {RECONNECT_SLEEP}s")
            log_info("Reconnect needed")

        except Exception as e:
            print("⚠️ Upstox WS loop error:", e)
            log_error(f"WS loop error: {e}")

        if RUNNING:
            time.sleep(RECONNECT_SLEEP)

    flush_open_candles()

    qt.join(timeout=10)
    ct.join(timeout=10)

    print("✅ Upstox engine stopped cleanly")
    log_info("Upstox engine stopped cleanly")


if __name__ == "__main__":
    print("🔥 STARTING UPSTOX WS ENGINE — BOOTSTRAP FULL → DYNAMIC TOP 300")
    run()
