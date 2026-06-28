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
from queue import Queue, Empty
from pathlib import Path
from datetime import datetime, timezone
from zoneinfo import ZoneInfo
from logging.handlers import RotatingFileHandler

import requests
import websockets
import psycopg2
from psycopg2.extras import execute_values

PROTO_DIR = Path("/mnt/d/Trading/scripts/intraday")
sys.path.append(str(PROTO_DIR))
import MarketDataFeed_pb2 as market_data_pb2


TOKEN_PATH = "/mnt/d/Trading/UpstoxToken/token.json"
WS_AUTH_URL = "https://api.upstox.com/v3/feed/market-data-feed/authorize"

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

# starter focused orderflow universe
INSTRUMENT_KEYS = [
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
    print(msg)
    logger.info(msg)


def log_warn(msg):
    print(msg)
    logger.warning(msg)


def log_error(msg):
    print(msg)
    logger.error(msg)


def stop_signal(sig, frame):
    global RUNNING
    RUNNING = False
    log_warn("🛑 Stop signal received")


signal.signal(signal.SIGINT, stop_signal)
signal.signal(signal.SIGTERM, stop_signal)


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


def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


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
    conn = get_conn()
    cur = conn.cursor()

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
            conn.rollback()
            log_error(f"❌ DB writer error: {e}")

        batch.clear()
        last_flush = now

    cur.close()
    conn.close()
    log_info("✅ DB writer stopped")


async def subscribe_depth30(ws):
    payload = {
        "guid": str(uuid.uuid4()),
        "method": "sub",
        "data": {
            "mode": SUBSCRIBE_MODE,
            "instrumentKeys": INSTRUMENT_KEYS,
        },
    }

    await ws.send(json.dumps(payload).encode("utf-8"))

    log_info(
        f"📡 Subscribed full_d30 instruments={len(INSTRUMENT_KEYS)}"
    )


async def ws_loop():
    token = load_token()
    ws_url = get_ws_url(token)

    async with websockets.connect(
        ws_url,
        additional_headers=[("Authorization", f"Bearer {token}")],
        ping_interval=20,
        ping_timeout=20,
        max_size=None,
        max_queue=None,
    ) as ws:

        log_info("🟢 Upstox full_d30 WS connected")

        await subscribe_depth30(ws)

        packet_count = 0
        row_count = 0

        while RUNNING:
            raw = await ws.recv()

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
    import threading

    log_info("🔥 STARTING UPSTOX ORDERFLOW DEPTH30 ENGINE")
    log_info(f"🎯 Symbols={len(INSTRUMENT_KEYS)} mode={SUBSCRIBE_MODE}")

    writer = threading.Thread(target=writer_loop, daemon=False)
    writer.start()

    try:
        asyncio.run(main_loop())
    except KeyboardInterrupt:
        pass

    global RUNNING
    RUNNING = False

    writer.join(timeout=5)

    log_info("✅ Upstox orderflow engine stopped cleanly")


if __name__ == "__main__":
    main()
