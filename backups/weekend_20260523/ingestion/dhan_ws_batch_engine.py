# =========================================================
# FINAL STABLE DHAN WS BATCH ENGINE — QUIET TERMINAL + LOG FILE
# WSL / LINUX VERSION
# =========================================================

import os
import csv
import json
import time
import signal
import struct
import logging
import threading
from logging.handlers import RotatingFileHandler
from queue import Queue, Empty
from datetime import datetime, timezone, timedelta, time as dtime
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import requests
import websocket
import psycopg2
import pandas as pd
from psycopg2.extras import execute_values

from ingestion.load_dhan_env import load_dhan_config


# =========================================================
# CONFIG
# =========================================================

CONFIG_PATH = "/mnt/e/Trading/Config/dhan.env"
DATA_FILE = "/mnt/e/Trading/Config/FINAL_DHAN_READY_CLEAN.csv"
CSV_ARCHIVE_DIR = "/mnt/e/Trading/MarketVault/ohlc_1m"

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"

CHUNK_SIZE = 25
SLEEP_BETWEEN_SUBSCRIBE = 4.5
RECONNECT_SLEEP_SECONDS = 90

QUOTE_BATCH_SIZE = 500
QUOTE_FLUSH_INTERVAL = 0.5

CANDLE_BATCH_SIZE = 500
CANDLE_FLUSH_INTERVAL = 2.0

TERMINAL_COUNT_EVERY = 5000

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN = dtime(9, 15)
MARKET_CLOSE = dtime(15, 30)


# =========================================================
# LOGGING
# =========================================================

LOG_DIR = "/mnt/e/Trading/Logs"
os.makedirs(LOG_DIR, exist_ok=True)

LOG_FILE = os.path.join(LOG_DIR, "dhan_ws_batch_engine.log")

logger = logging.getLogger("DHAN_WS")
logger.setLevel(logging.INFO)

formatter = logging.Formatter("%(asctime)s | %(levelname)s | %(message)s")

file_handler = RotatingFileHandler(
    LOG_FILE,
    maxBytes=50 * 1024 * 1024,
    backupCount=5
)
file_handler.setFormatter(formatter)

if not logger.handlers:
    logger.addHandler(file_handler)


def log_info(msg):
    logger.info(msg)


def log_error(msg):
    logger.error(msg)


def log_warning(msg):
    logger.warning(msg)


# =========================================================
# GLOBALS
# =========================================================

RUNNING = True
WS_APP = None
STOP_EVENT = threading.Event()

candles = {}
candles_lock = threading.Lock()

quote_queue = Queue(maxsize=200000)
candle_queue = Queue(maxsize=100000)

packet_counter = 0
quote_counter = 0
last_quote_fingerprint = {}
last_flush_minute = None


# =========================================================
# SAFE STOP
# =========================================================

def stop_signal(sig, frame):
    global RUNNING, WS_APP

    if not RUNNING:
        return

    print("\n🛑 Stop signal received. Closing safely...")
    log_info("STOP signal received")

    RUNNING = False
    STOP_EVENT.set()

    try:
        if WS_APP:
            WS_APP.close()
    except Exception:
        pass


signal.signal(signal.SIGINT, stop_signal)
signal.signal(signal.SIGTERM, stop_signal)


# =========================================================
# HELPERS
# =========================================================

def now_ist():
    return datetime.now(IST)


def interruptible_sleep(seconds):
    end = time.time() + seconds
    while RUNNING and time.time() < end:
        time.sleep(0.2)


def is_market_hours(ts_local):
    if ts_local.date() != now_ist().date():
        return False
    return MARKET_OPEN <= ts_local.time() <= MARKET_CLOSE


def get_valid_tick_dt(epoch_seconds):
    current = now_ist()

    try:
        if epoch_seconds and int(epoch_seconds) > 1000000000:
            dt = datetime.fromtimestamp(
                int(epoch_seconds),
                tz=timezone.utc
            ).astimezone(IST)

            if dt > current + timedelta(minutes=2):
                return current

            if (current - dt).total_seconds() > 900:
                return current

            return dt

    except Exception:
        return current

    return current


def epoch_to_local_minute(epoch_seconds):
    return get_valid_tick_dt(epoch_seconds).replace(second=0, microsecond=0)


def build_ws_url(token, client_id):
    return (
        "wss://api-feed.dhan.co"
        f"?version=2"
        f"&token={quote_plus(token)}"
        f"&clientId={quote_plus(client_id)}"
        f"&authType=2"
    )


def chunk_list(lst, size):
    return [lst[i:i + size] for i in range(0, len(lst), size)]


# =========================================================
# LOAD CONFIG
# =========================================================

print("📂 Using config:", CONFIG_PATH)
print("📂 Using data:", DATA_FILE)
print("🧾 Log file:", LOG_FILE)

config = load_dhan_config(CONFIG_PATH)

CLIENT_ID = str(config.get("DHAN_CLIENT_ID") or "").strip()
TOKEN = str(config.get("DHAN_ACCESS_TOKEN") or "").strip()

print("✅ Credentials loaded")
print("CLIENT_ID:", CLIENT_ID)
print("🔐 TOKEN LENGTH:", len(TOKEN))


def validate_token(token, client_id):
    try:
        r = requests.get(
            "https://api.dhan.co/v2/profile",
            headers={
                "access-token": token,
                "client-id": client_id,
            },
            timeout=15,
        )
        print("🔎 Token validation status:", r.status_code)
        return r.status_code == 200
    except Exception as e:
        print("❌ Token validation error:", e)
        log_error(f"Token validation error: {e}")
        return False


if not validate_token(TOKEN, CLIENT_ID):
    print("❌ Invalid / expired token")
    raise SystemExit

print("✅ Token validated")


# =========================================================
# LOAD SECURITY IDS
# =========================================================

def load_security_ids():
    df = pd.read_csv(DATA_FILE)
    df.columns = [c.strip().lower() for c in df.columns]

    if "security_id" not in df.columns:
        raise ValueError(f"security_id column missing. Columns={list(df.columns)}")

    df = df[df["security_id"].notna()].copy()

    df["security_id"] = (
        df["security_id"]
        .astype(str)
        .str.strip()
        .str.replace(".0", "", regex=False)
    )

    df = df[df["security_id"].str.isnumeric()]
    df = df.drop_duplicates(subset=["security_id"])

    ids = df["security_id"].tolist()

    print(f"📊 Total stocks loaded: {len(ids)}")
    log_info(f"Loaded security IDs: {len(ids)}")

    return ids


instrument_keys = load_security_ids()
instrument_chunks = chunk_list(instrument_keys, CHUNK_SIZE)

print(f"📦 Total subscribe chunks: {len(instrument_chunks)}")


# =========================================================
# DB SETUP
# =========================================================

def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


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
        ALTER TABLE {SCHEMA}.dhan_quote_state
        ADD COLUMN IF NOT EXISTS security_id TEXT;
    """)

    cur.execute(f"""
        ALTER TABLE {SCHEMA}.dhan_quote_state
        ADD COLUMN IF NOT EXISTS updated_at TIMESTAMP DEFAULT NOW();
    """)

    conn.commit()
    cur.close()
    conn.close()

    print("✅ DB tables ready")
    log_info("DB tables ready")


setup_db()


# =========================================================
# CSV VAULT
# =========================================================

def ensure_csv_dir():
    os.makedirs(CSV_ARCHIVE_DIR, exist_ok=True)


def csv_file_for_day(ts):
    day = ts.strftime("%Y_%m_%d")
    return os.path.join(CSV_ARCHIVE_DIR, f"dhan_ohlc_1m_{day}.csv")


def append_candles_to_csv(rows):
    if not rows:
        return

    ensure_csv_dir()
    by_file = {}

    for row in rows:
        path = csv_file_for_day(row[1])
        by_file.setdefault(path, []).append(row)

    for path, file_rows in by_file.items():
        exists = os.path.exists(path)

        with open(path, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)

            if not exists:
                writer.writerow([
                    "instrument_key",
                    "ts",
                    "open",
                    "high",
                    "low",
                    "close",
                    "volume",
                    "source",
                ])

            for r in file_rows:
                writer.writerow([
                    r[0],
                    r[1],
                    r[2],
                    r[3],
                    r[4],
                    r[5],
                    r[6],
                    "dhan_ws",
                ])


# =========================================================
# PACKET DECODER
# =========================================================

def decode_packet(message):
    if len(message) < 50:
        return None

    try:
        response_code = message[0]

        if response_code != 4:
            return None

        return {
            "type": "quote",
            "security_id": str(struct.unpack("<I", message[4:8])[0]),
            "ltp": struct.unpack("<f", message[8:12])[0],
            "ltq": int(struct.unpack("<H", message[12:14])[0]),
            "ltt": int(struct.unpack("<I", message[14:18])[0]),
            "atp": struct.unpack("<f", message[18:22])[0],
            "volume": int(struct.unpack("<I", message[22:26])[0]),
            "total_sell_qty": int(struct.unpack("<I", message[26:30])[0]),
            "total_buy_qty": int(struct.unpack("<I", message[30:34])[0]),
            "day_open": struct.unpack("<f", message[34:38])[0],
            "day_close": struct.unpack("<f", message[38:42])[0],
            "day_high": struct.unpack("<f", message[42:46])[0],
            "day_low": struct.unpack("<f", message[46:50])[0],
        }

    except Exception:
        return None


# =========================================================
# DUPLICATE FILTER
# =========================================================

def quote_fingerprint(pkt):
    return (
        pkt["security_id"],
        pkt["ltt"],
        round(float(pkt["ltp"]), 4),
        int(pkt["volume"]),
        int(pkt["ltq"]),
    )


def is_duplicate_quote(pkt):
    sec = pkt["security_id"]
    fp = quote_fingerprint(pkt)

    if last_quote_fingerprint.get(sec) == fp:
        return True

    last_quote_fingerprint[sec] = fp
    return False


# =========================================================
# QUEUE HELPERS
# =========================================================

def queue_quote(pkt, ts_value):
    security_id = str(pkt["security_id"])
    instrument_key = f"DHAN|{security_id}"

    quote_queue.put_nowait((
        instrument_key,
        security_id,
        ts_value.replace(tzinfo=None),
        pkt["ltp"],
        pkt["ltq"],
        pkt["atp"],
        pkt["volume"],
        pkt["total_sell_qty"],
        pkt["total_buy_qty"],
        pkt["day_open"],
        pkt["day_close"],
        pkt["day_high"],
        pkt["day_low"],
        "dhan_ws",
    ))


def update_candle(pkt):
    security_id = str(pkt["security_id"])
    instrument_key = f"DHAN|{security_id}"

    ltp = float(pkt["ltp"])
    ltq = int(pkt["ltq"])
    volume = int(pkt["volume"])

    minute_ts = epoch_to_local_minute(pkt["ltt"])

    if not is_market_hours(minute_ts):
        return

    with candles_lock:
        if security_id not in candles:
            candles[security_id] = {
                "instrument_key": instrument_key,
                "minute_ts": minute_ts,
                "open": ltp,
                "high": ltp,
                "low": ltp,
                "close": ltp,
                "volume_last": volume,
                "volume": ltq,
            }
            return

        c = candles[security_id]

        if c["minute_ts"] != minute_ts:
            candle_queue.put((
                c["instrument_key"],
                c["minute_ts"].replace(tzinfo=None),
                c["open"],
                c["high"],
                c["low"],
                c["close"],
                c["volume"],
            ))

            candles[security_id] = {
                "instrument_key": instrument_key,
                "minute_ts": minute_ts,
                "open": ltp,
                "high": ltp,
                "low": ltp,
                "close": ltp,
                "volume_last": volume,
                "volume": ltq,
            }
            return

        c["high"] = max(c["high"], ltp)
        c["low"] = min(c["low"], ltp)
        c["close"] = ltp

        if volume >= c["volume_last"]:
            c["volume"] += volume - c["volume_last"]

        c["volume_last"] = volume


# =========================================================
# QUOTE WRITER
# =========================================================

def quote_writer():
    conn = get_conn()
    cur = conn.cursor()

    batch = []
    last_flush = time.time()

    while RUNNING or not quote_queue.empty():
        try:
            item = quote_queue.get(timeout=0.1)
            batch.append(item)
        except Empty:
            pass

        now = time.time()

        should_flush = (
            len(batch) >= QUOTE_BATCH_SIZE
            or (now - last_flush) >= QUOTE_FLUSH_INTERVAL
            or (not RUNNING and batch)
        )

        if not should_flush:
            continue

        try:
            deduped = {}

            for row in batch:
                deduped[row[0]] = row

            clean_batch = list(deduped.values())

            if clean_batch:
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
                        ltq = EXCLUDED.ltq,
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
                    clean_batch,
                    page_size=QUOTE_BATCH_SIZE
                )

                conn.commit()

                log_info(
                    f"QUOTE_BATCH saved={len(clean_batch)} raw={len(batch)}"
                )

        except Exception as e:
            conn.rollback()
            print("❌ Quote batch DB error:", e)
            log_error(f"Quote batch DB error: {e}")

        finally:
            batch.clear()
            last_flush = now


# =========================================================
# CANDLE WRITER
# =========================================================

def candle_writer():
    conn = get_conn()
    cur = conn.cursor()

    batch = []
    last_flush = time.time()

    while RUNNING or not candle_queue.empty():
        try:
            item = candle_queue.get(timeout=0.2)
            batch.append(item)
        except Empty:
            pass

        now = time.time()

        should_flush = (
            len(batch) >= CANDLE_BATCH_SIZE
            or (now - last_flush) >= CANDLE_FLUSH_INTERVAL
            or (not RUNNING and batch)
        )

        if not should_flush:
            continue

        try:
            deduped = {}

            for row in batch:
                key = (row[0], row[1])

                if key not in deduped:
                    deduped[key] = list(row)
                else:
                    existing = deduped[key]
                    existing[3] = max(float(existing[3]), float(row[3]))
                    existing[4] = min(float(existing[4]), float(row[4]))
                    existing[5] = row[5]
                    existing[6] = max(float(existing[6]), float(row[6]))

            clean_batch = [tuple(v) for v in deduped.values()]

            if clean_batch:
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
                    DO NOTHING
                    """,
                    clean_batch,
                    page_size=CANDLE_BATCH_SIZE
                )

                conn.commit()
                append_candles_to_csv(clean_batch)

                log_info(
                    f"CANDLE_BATCH saved={len(clean_batch)} raw={len(batch)}"
                )

        except Exception as e:
            conn.rollback()
            print("❌ Candle batch DB/CSV error:", e)
            log_error(f"Candle batch DB/CSV error: {e}")

        finally:
            batch.clear()
            last_flush = now


# =========================================================
# WS HANDLERS
# =========================================================

def on_open(ws):

    print("🟢 WS Connected")

    log_info("WS connected")

    delay = SLEEP_BETWEEN_SUBSCRIBE

    for i, chunk in enumerate(
        instrument_chunks,
        start=1
    ):

        # -----------------------------------------
        # SAFE STOP
        # -----------------------------------------

        if not RUNNING:

            try:
                ws.close()
            except Exception:
                pass

            return

        # -----------------------------------------
        # SAFE SOCKET CHECK
        # -----------------------------------------

        try:

            if ws.sock is None:

                print("⚠️ WS socket missing")

                log_warning("WS socket missing")

                return

            if not ws.sock.connected:

                print("⚠️ WS socket disconnected")

                log_warning("WS socket disconnected")

                return

        except Exception as e:

            print("⚠️ Socket validation error:", e)

            log_error(
                f"Socket validation error: {e}"
            )

            return

        # -----------------------------------------
        # SUBSCRIBE MESSAGE
        # -----------------------------------------

        subscribe_msg = {

            "RequestCode": 17,

            "InstrumentCount": len(chunk),

            "InstrumentList": [

                {
                    "ExchangeSegment": "NSE_EQ",
                    "SecurityId": str(k)
                }

                for k in chunk
            ],
        }

        # -----------------------------------------
        # SEND SUBSCRIBE
        # -----------------------------------------

        try:

            ws.send(json.dumps(subscribe_msg))

            print(
                f"📤 Chunk {i}/{len(instrument_chunks)} "
                f"→ {len(chunk)} instruments "
                f"| delay={delay:.1f}s"
            )

            log_info(
                f"SUBSCRIBE chunk={i} "
                f"size={len(chunk)} "
                f"delay={delay}"
            )


            interruptible_sleep(delay)

            # -------------------------------------
            # GRADUAL BACKOFF
            # -------------------------------------

            if i % 5 == 0:
                delay += 0.15

        except Exception as e:

            print(
                f"❌ Subscribe error chunk {i}: {e}"
            )

            log_error(
                f"Subscribe error chunk {i}: {e}"
            )

            try:                ws.close()
            except Exception:
                pass

            return

    # ---------------------------------------------
    # SUCCESS
    # ---------------------------------------------

    print(
        f"✅ ALL {len(instrument_keys)} "
        f"STOCKS SUBSCRIBED SAFELY"
    )

    print("🟢 ENTERING LIVE STREAM MODE")

    log_info(
        f"ALL {len(instrument_keys)} "
        f"STOCKS SUBSCRIBED"
    )

    log_info("LIVE STREAM ACTIVE")

def on_message(ws, message):
    global packet_counter, quote_counter

    packet_counter += 1

    try:
        if not isinstance(message, bytes):
            return

        pkt = decode_packet(message)

        if not pkt:
            return

        if pkt["type"] != "quote":
            return

        if is_duplicate_quote(pkt):
            return

        quote_counter += 1

        ts_value = get_valid_tick_dt(pkt["ltt"])

        queue_quote(pkt, ts_value)
        update_candle(pkt)

        if quote_counter % TERMINAL_COUNT_EVERY == 0:
            msg = (
                f"📊 QUOTES={quote_counter:,} "
                f"PACKETS={packet_counter:,} "
                f"QUOTE_Q={quote_queue.qsize()} "
                f"CANDLE_Q={candle_queue.qsize()}"
            )

            print(msg)

            log_info(
                f"QUOTES={quote_counter} "
                f"PACKETS={packet_counter} "
                f"QUOTE_Q={quote_queue.qsize()} "
                f"CANDLE_Q={candle_queue.qsize()}"
            )

    except Exception as e:
        print("⚠️ Message error:", e)
        log_error(f"Message error: {e}")


def on_close(ws, code, msg):
    print("🔌 WS CLOSED:", code, msg)
    log_warning(f"WS closed code={code} msg={msg}")


def on_error(ws, error):

    try:

        err = str(error)

    except Exception:

        err = "UNKNOWN_ERROR"

    # -----------------------------------------
    # IGNORE NORMAL CLOSED SOCKET ERRORS
    # -----------------------------------------

    ignored = [

        "socket is already closed",

        "'NoneType' object has no attribute 'sock'",

        "Connection to remote host was lost",

        "Broken pipe",

        "Connection reset by peer",

    ]

    for x in ignored:

        if x in err:

            log_warning(
                f"Ignored WS error: {err}"
            )

            return

    # -----------------------------------------
    # REAL ERROR
    # -----------------------------------------

    print("⚠️ WS Error:", err)

    log_error(f"WS error: {err}")

# =========================================================
# FINAL FLUSH
# =========================================================

def flush_all_open_candles():
    print("🧹 Final candle flush...")
    log_info("Final candle flush started")

    with candles_lock:
        for _, c in list(candles.items()):
            candle_queue.put((
                c["instrument_key"],
                c["minute_ts"].replace(tzinfo=None),
                c["open"],
                c["high"],
                c["low"],
                c["close"],
                c["volume"],
            ))


# =========================================================
# RUN
# =========================================================

def run_ws():
    global WS_APP, RUNNING

    quote_thread = threading.Thread(target=quote_writer, daemon=False)
    candle_thread = threading.Thread(target=candle_writer, daemon=False)

    quote_thread.start()
    candle_thread.start()

    while RUNNING:
        try:
            ws_url = build_ws_url(TOKEN, CLIENT_ID)

            print("\n🚀 Connecting to Dhan WS Batch Engine...")
            print("🌐 URL:", ws_url[:120] + "...")

            log_info("Connecting to Dhan websocket")

            WS_APP = websocket.WebSocketApp(
                ws_url,
                on_open=on_open,
                on_message=on_message,
                on_close=on_close,
                on_error=on_error,
            )

            WS_APP.run_forever(
                ping_interval=20,
                ping_timeout=10,
        skip_utf8_validation=True
            )

        except KeyboardInterrupt:
            RUNNING = False
            STOP_EVENT.set()
            break

        except Exception as e:
            print("⚠️ WS loop error:", e)
            log_error(f"WS loop error: {e}")

        if RUNNING:
            print(f"🔁 Reconnecting in {RECONNECT_SLEEP_SECONDS}s...")
            log_warning(f"Reconnecting in {RECONNECT_SLEEP_SECONDS}s")
            interruptible_sleep(RECONNECT_SLEEP_SECONDS)

    flush_all_open_candles()

    print("⏳ Waiting for writer threads...")
    quote_thread.join(timeout=5)
    candle_thread.join(timeout=5)

    print("✅ Engine stopped cleanly")
    log_info("Engine stopped cleanly")


# =========================================================
# MAIN
# =========================================================

if __name__ == "__main__":
    print("🔥 STARTING DHAN WS BATCH ENGINE")
    run_ws()
