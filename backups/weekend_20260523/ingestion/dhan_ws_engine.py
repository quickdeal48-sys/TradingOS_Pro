# =========================================================
# DHAN WS ENGINE — E DRIVE PRO SAFE VERSION
# Writes 1-minute candles to trading_os_pro.ohlc_1m
# Writes latest quote state to trading_os_pro.dhan_quote_state
# =========================================================

import sys
import json
import time
import signal
import struct
from datetime import datetime, timezone, timedelta, time as dtime
from urllib.parse import quote_plus
from zoneinfo import ZoneInfo

import requests
import websocket
import psycopg2
import pandas as pd

from ingestion.load_dhan_env import load_dhan_config


# =========================
# GLOBALS
# =========================

RUNNING = True
WS_APP = None

candles = {}
packet_counter = 0
quote_counter = 0
last_flush_minute = None
bad_ts_counter = 0

last_quote_fingerprint = {}
prev_close_map = {}

IST = ZoneInfo("Asia/Kolkata")

MARKET_OPEN = dtime(9, 15)
MARKET_CLOSE = dtime(15, 30)

# =========================
# RETRY CONFIG (ADD HERE)
# =========================

MAX_RETRIES = 3
RETRY_DELAY = 2

# =========================
# CONFIG — E DRIVE
# =========================

CONFIG_PATH = "/mnt/e/Trading/Config/dhan.env"
DATA_FILE = "/mnt/e/Trading/Config/FINAL_DHAN_READY_CLEAN.csv"

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

CHUNK_SIZE = 100
SLEEP_BETWEEN_SUBSCRIBE = 1.2
RAW_PACKET_LOG_EVERY = 500
QUOTE_LOG_EVERY = 100
MAX_BAD_TS_LOGS = 50

RECONNECT_SLEEP_SECONDS = 10


print("📂 Using config:", CONFIG_PATH)
print("📂 Using data:", DATA_FILE)


# =========================
# SAFE STOP (FINAL FIXED)
# =========================

def stop_signal(sig, frame):
    global RUNNING, WS_APP

    print("\n🛑 Stopping WS engine safely...")

    RUNNING = False

    try:
        if WS_APP:
            WS_APP.close()
    except Exception as e:
        print("⚠️ WS close error:", e)

    # Give time for WS to close properly
    time.sleep(1)

    print("✅ WS stopped cleanly")
    sys.exit(0)


signal.signal(signal.SIGINT, stop_signal)
signal.signal(signal.SIGTERM, stop_signal)

# =========================
# LOAD DHAN CONFIG
# =========================

try:
    config = load_dhan_config(CONFIG_PATH)
except Exception as e:
    print("❌ Config load error:", e)
    sys.exit(1)

CLIENT_ID = str(config.get("DHAN_CLIENT_ID") or "").strip()
TOKEN = str(config.get("DHAN_ACCESS_TOKEN") or "").strip()

if not CLIENT_ID or not TOKEN:
    print("❌ Missing DHAN_CLIENT_ID or DHAN_ACCESS_TOKEN in dhan.env")
    sys.exit(1)

print("✅ Credentials loaded")
print("CLIENT_ID:", CLIENT_ID)
print("🔐 TOKEN LENGTH:", len(TOKEN))


# =========================
# TOKEN VALIDATION
# =========================

def validate_token(token: str, client_id: str) -> bool:
    try:
        url = "https://api.dhan.co/v2/profile"

        headers = {
            "access-token": token,
            "client-id": client_id,
        }

        r = requests.get(url, headers=headers, timeout=15)

        print("🔎 Token validation status:", r.status_code)

        if r.status_code != 200:
            print("REST RESPONSE:", r.text[:500])
            return False

        print("✅ Dhan profile check successful")
        return True

    except Exception as e:
        print("❌ Token validation error:", e)
        return False


if not validate_token(TOKEN, CLIENT_ID):
    print("❌ Invalid or expired Dhan token")
    sys.exit(1)


# =========================
# WS URL
# =========================

def build_ws_url(token: str, client_id: str) -> str:
    return (
        "wss://api-feed.dhan.co"
        f"?version=2"
        f"&token={quote_plus(token)}"
        f"&clientId={quote_plus(client_id)}"
        f"&authType=2"
    )


# =========================
# LOAD SECURITY IDS
# =========================

def load_security_ids() -> list[str]:
    try:
        df = pd.read_csv(DATA_FILE)

        df.columns = [c.strip().lower() for c in df.columns]

        if "security_id" not in df.columns:
            print("❌ CSV columns found:", list(df.columns))
            raise ValueError("security_id column not found")

        df = df[df["security_id"].notna()].copy()

        df["security_id"] = (
            df["security_id"]
            .astype(str)
            .str.strip()
            .str.replace(".0", "", regex=False)
        )

        df = df[df["security_id"].str.isnumeric()]
        df["security_id_num"] = df["security_id"].astype(int)

        df = df[
            (df["security_id_num"] > 0) &
            (df["security_id_num"] < 10000000)
        ].copy()

        df = df.drop_duplicates(subset=["security_id"])

        ids = df["security_id"].astype(str).tolist()

        if not ids:
            raise ValueError("No valid security_id found")

        print(f"📊 Total clean Dhan security IDs loaded: {len(ids)}")
        return ids

    except Exception as e:
        print("❌ Instrument load error:", e)
        print("⚠️ Falling back to test security_id: 1333")
        return ["1333"]


def chunk_list(lst, size):
    return [lst[i:i + size] for i in range(0, len(lst), size)]


instrument_keys = load_security_ids()
instrument_chunks = chunk_list(instrument_keys, CHUNK_SIZE)

print(f"📦 Total subscribe chunks: {len(instrument_chunks)}")


# =========================
# DB SETUP
# =========================

try:
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    cur = conn.cursor()

    cur.execute("CREATE SCHEMA IF NOT EXISTS trading_os_pro;")

    cur.execute("""
        CREATE TABLE IF NOT EXISTS trading_os_pro.ohlc_1m (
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

    cur.execute("""
        CREATE TABLE IF NOT EXISTS trading_os_pro.dhan_quote_state (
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

    conn.commit()

    print("✅ DB ready: trading_os_pro")

except Exception as e:
    print("❌ DB setup error:", e)
    sys.exit(1)


# =========================
# TIME HELPERS
# =========================

def now_ist():
    return datetime.now(IST)


def is_market_hours(ts_local: datetime) -> bool:
    current = now_ist()

    if ts_local.date() != current.date():
        return False

    t = ts_local.time()
    return MARKET_OPEN <= t <= MARKET_CLOSE


def get_valid_tick_dt(epoch_seconds):
    global bad_ts_counter

    current = now_ist()

    try:
        if epoch_seconds and int(epoch_seconds) > 1000000000:
            dt = datetime.fromtimestamp(
                int(epoch_seconds),
                tz=timezone.utc
            ).astimezone(IST)

            if dt > current + timedelta(minutes=2):
                if bad_ts_counter < MAX_BAD_TS_LOGS:
                    print(f"🚫 Future tick rejected: {dt} > {current}")
                    bad_ts_counter += 1
                return current

            if (current - dt).total_seconds() > 900:
                if bad_ts_counter < MAX_BAD_TS_LOGS:
                    print(f"🚫 Stale tick adjusted: {dt}")
                    bad_ts_counter += 1
                return current

            return dt

    except Exception as e:
        if bad_ts_counter < MAX_BAD_TS_LOGS:
            print(f"⚠️ Timestamp parse error epoch={epoch_seconds}: {e}")
            bad_ts_counter += 1

    return current


def epoch_to_local_minute(epoch_seconds):
    dt = get_valid_tick_dt(epoch_seconds)
    return dt.replace(second=0, microsecond=0)


# =========================
# DUPLICATE FILTER
# =========================

def quote_fingerprint(pkt):
    return (
        pkt.get("security_id"),
        pkt.get("ltt"),
        round(float(pkt.get("ltp") or 0.0), 4),
        int(pkt.get("volume") or 0),
        int(pkt.get("ltq") or 0),
    )


def is_duplicate_quote(pkt):
    sec = pkt["security_id"]
    fp = quote_fingerprint(pkt)

    old = last_quote_fingerprint.get(sec)

    if old == fp:
        return True

    last_quote_fingerprint[sec] = fp
    return False


# =========================
# DB WRITE HELPERS
# =========================

def flush_single_candle(security_id):
    c = candles.get(security_id)

    if not c:
        return

    if c["open"] is None or c["minute_ts"] is None:
        return

    if c["ltq_sum"] <= 0 and c["volume"] <= 0:
        return

    try:
        cur.execute("""
            INSERT INTO trading_os_pro.ohlc_1m
                (instrument_key, ts, open, high, low, close, volume)
            VALUES
                (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET
                high = GREATEST(trading_os_pro.ohlc_1m.high, EXCLUDED.high),
                low = LEAST(trading_os_pro.ohlc_1m.low, EXCLUDED.low),
                close = EXCLUDED.close,
                volume = GREATEST(trading_os_pro.ohlc_1m.volume, EXCLUDED.volume);
        """, (
            c["instrument_key"],
            c["minute_ts"].replace(tzinfo=None),
            c["open"],
            c["high"],
            c["low"],
            c["close"],
            c["volume"],
        ))

        conn.commit()

        delta = c["buy_qty"] - c["sell_qty"]

        print(
            f"🕯️ Saved {security_id} @ {c['minute_ts']} "
            f"O={c['open']:.2f} "
            f"H={c['high']:.2f} "
            f"L={c['low']:.2f} "
            f"C={c['close']:.2f} "
            f"VOL={c['volume']} "
            f"LTQ_SUM={c['ltq_sum']} "
            f"DELTA={delta}"
        )

    except Exception as e:
        conn.rollback()
        print("❌ Candle DB error:", e)


def upsert_quote_state(pkt, ts_value):
    try:
        security_id = str(pkt["security_id"])
        instrument_key = f"DHAN|{security_id}"

        cur.execute("""
            INSERT INTO trading_os_pro.dhan_quote_state (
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
                source,
                updated_at
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, NOW())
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
                updated_at = NOW();
        """, (
            instrument_key,
            security_id,
            ts_value.replace(tzinfo=None),
            pkt.get("ltp"),
            pkt.get("ltq"),
            pkt.get("atp"),
            pkt.get("volume"),
            pkt.get("total_sell_qty"),
            pkt.get("total_buy_qty"),
            pkt.get("day_open"),
            pkt.get("day_close"),
            pkt.get("day_high"),
            pkt.get("day_low"),
            "dhan_ws",
        ))

        conn.commit()

    except Exception as e:
        conn.rollback()
        print("❌ Quote state DB error:", e)


# =========================
# CANDLE LOGIC
# =========================

def update_candle_from_quote(pkt):
    security_id = str(pkt["security_id"])
    instrument_key = f"DHAN|{security_id}"

    ltp = float(pkt.get("ltp") or 0.0)

    if ltp <= 0:
        return

    ltq = int(pkt.get("ltq") or 0)
    volume = int(pkt.get("volume") or 0)

    minute_ts = epoch_to_local_minute(pkt.get("ltt"))

    if not is_market_hours(minute_ts):
        return

    if security_id not in candles:
        candles[security_id] = {
            "instrument_key": instrument_key,
            "minute_ts": minute_ts,
            "open": ltp,
            "high": ltp,
            "low": ltp,
            "close": ltp,
            "volume_last": volume,
            "volume": 0,
            "buy_qty": int(pkt.get("total_buy_qty") or 0),
            "sell_qty": int(pkt.get("total_sell_qty") or 0),
            "ltq_sum": ltq,
        }
        return

    c = candles[security_id]

    if c["minute_ts"] != minute_ts:
        flush_single_candle(security_id)

        candles[security_id] = {
            "instrument_key": instrument_key,
            "minute_ts": minute_ts,
            "open": ltp,
            "high": ltp,
            "low": ltp,
            "close": ltp,
            "volume_last": volume,
            "volume": 0,
            "buy_qty": int(pkt.get("total_buy_qty") or 0),
            "sell_qty": int(pkt.get("total_sell_qty") or 0),
            "ltq_sum": ltq,
        }
        return

    c["high"] = max(c["high"], ltp)
    c["low"] = min(c["low"], ltp)
    c["close"] = ltp

    if volume > 0:
        if c["volume_last"] > 0 and volume >= c["volume_last"]:
            c["volume"] += volume - c["volume_last"]
        elif c["volume_last"] == 0:
            c["volume"] += ltq

        c["volume_last"] = volume
    else:
        c["volume"] += ltq

    c["buy_qty"] = int(pkt.get("total_buy_qty") or c["buy_qty"])
    c["sell_qty"] = int(pkt.get("total_sell_qty") or c["sell_qty"])
    c["ltq_sum"] += ltq


def periodic_forced_flush():
    global last_flush_minute

    now_minute = now_ist().replace(second=0, microsecond=0)

    if last_flush_minute is None:
        last_flush_minute = now_minute
        return

    if now_minute > last_flush_minute:
        print(f"🧹 Periodic flush: {last_flush_minute} -> {now_minute}")

        for security_id, c in list(candles.items()):
            if c["minute_ts"] < now_minute:
                flush_single_candle(security_id)

        last_flush_minute = now_minute


# =========================
# PACKET DECODER
# =========================

def decode_packet(message: bytes):
    if len(message) < 8:
        return {
            "type": "short",
            "raw_len": len(message),
        }

    try:
        response_code = message[0]
        message_length = struct.unpack("<H", message[1:3])[0]
        exchange_segment = message[3]
        security_id = str(struct.unpack("<I", message[4:8])[0])

        base = {
            "response_code": response_code,
            "message_length": message_length,
            "exchange_segment": exchange_segment,
            "security_id": security_id,
            "raw_len": len(message),
        }

        if response_code == 1:
            return {
                "type": "heartbeat",
                **base,
            }

        if response_code == 52:
            payload_hex = message[8:].hex() if len(message) > 8 else ""
            return {
                "type": "subscription_ack",
                "payload_hex": payload_hex,
                **base,
            }

        if response_code == 2 and len(message) >= 16:
            return {
                "type": "ticker",
                "ltp": struct.unpack("<f", message[8:12])[0],
                "ltt": struct.unpack("<I", message[12:16])[0],
                **base,
            }

        if response_code == 6 and len(message) >= 16:
            return {
                "type": "prev_close",
                "prev_close": struct.unpack("<f", message[8:12])[0],
                "prev_oi": struct.unpack("<I", message[12:16])[0],
                **base,
            }

        if response_code == 4 and len(message) >= 50:
            return {
                "type": "quote",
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
                **base,
            }

        payload_hex = message[8:40].hex() if len(message) > 8 else ""

        return {
            "type": "unknown",
            "payload_hex": payload_hex,
            **base,
        }

    except Exception as e:
        return {
            "type": "decode_error",
            "error": str(e),
            "raw_len": len(message),
            "first_32_hex": message[:32].hex(),
        }

# =========================
# SAFE SEND (ADD HERE)
# =========================

def safe_send(ws, msg):
    try:
        ws.send(json.dumps(msg))
        return True
    except Exception as e:
        print("❌ Send error:", e)
        return False

# =========================
# WS HANDLERS
# =========================

def on_open(ws):
    print("🔗 WS Connected")

    total = 0

    for i, chunk in enumerate(instrument_chunks, start=1):

        if not RUNNING:
            return

        retry_count = 0
        success = False

        while retry_count < MAX_RETRIES and not success:
            try:
                msg = {
                    "RequestCode": 17,
                    "InstrumentCount": len(chunk),
                    "InstrumentList": [
                        {"ExchangeSegment": "NSE_EQ", "SecurityId": k}
                        for k in chunk
                    ],
                }

        if not safe_send(ws, msg):
                return
                print(f"📤 Sent chunk {i}/{len(instrument_chunks)} → {len(chunk)}")

                total += len(chunk)
                success = True

                time.sleep(SLEEP_BETWEEN_SUBSCRIBE)

            except Exception as e:
                retry_count += 1

                print(f"⚠️ Retry {retry_count}/{MAX_RETRIES} for chunk {i}: {e}")

                time.sleep(RETRY_DELAY)

                # If socket closed → break and let reconnect happen
                if not ws.sock or not ws.sock.connected:
                    print("❌ Socket closed during subscribe → reconnect needed")
                    return

        if not success:
            print(f"❌ FAILED chunk {i} after retries → skipping")
            continue

    print(f"✅ ALL {total} INSTRUMENTS SUBSCRIBED")

def on_message(ws, message):
    global packet_counter, quote_counter

    packet_counter += 1

    try:
        periodic_forced_flush()

        if not isinstance(message, bytes):
            print("📨 TEXT:", message)
            return

        if packet_counter % RAW_PACKET_LOG_EVERY == 0:
            print(
                f"📦 RAW PACKET #{packet_counter} "
                f"LEN={len(message)} "
                f"FIRST16={message[:16].hex()}"
            )

        pkt = decode_packet(message)

        pkt_type = pkt.get("type")

        if pkt_type == "subscription_ack":
            print("✅ SUB ACK:", pkt.get("payload_hex", "")[:120])
            return

        if pkt_type == "heartbeat":
            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print("💓 HEARTBEAT")
            return

        if pkt_type == "quote":
            if is_duplicate_quote(pkt):
                return

            quote_counter += 1

            ts_value = get_valid_tick_dt(pkt.get("ltt"))

            update_candle_from_quote(pkt)
            upsert_quote_state(pkt, ts_value)

            if quote_counter % QUOTE_LOG_EVERY == 0:
                delta = int(pkt.get("total_buy_qty") or 0) - int(pkt.get("total_sell_qty") or 0)

                print(
                    f"📊 QUOTE#{quote_counter} "
                    f"sec={pkt['security_id']} "
                    f"LTP={pkt['ltp']:.2f} "
                    f"LTQ={pkt['ltq']} "
                    f"VOL={pkt['volume']} "
                    f"DELTA={delta} "
                    f"TS={ts_value}"
                )

            return

        if pkt_type == "ticker":
            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print(
                    f"📍 TICKER sec={pkt['security_id']} "
                    f"LTP={pkt['ltp']:.2f}"
                )
            return

        if pkt_type == "prev_close":
            prev_close_map[pkt["security_id"]] = pkt["prev_close"]

            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print(
                    f"📘 PREV CLOSE sec={pkt['security_id']} "
                    f"prev_close={pkt['prev_close']:.2f}"
                )
            return

        if pkt_type == "short":
            print("⚠️ SHORT PACKET:", pkt)
            return

        if pkt_type == "decode_error":
            print("⚠️ DECODE ERROR:", pkt)
            return

        if pkt_type == "unknown":
            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print("⚠️ UNKNOWN PACKET:", pkt)
            return

    except Exception as e:
        print("⚠️ Message handling error:", e)


def on_close(ws, code, msg):
    print("🔌 WS CLOSED", code, msg)

    if RUNNING:
        print("🔁 Will reconnect automatically...")

def on_error(ws, error):
    print("⚠️ WS Error:", error)


# =========================
# FINAL FLUSH
# =========================

def flush_all_candles_before_exit():
    print("🧹 Flushing in-memory candles before exit...")

    for security_id in list(candles.keys()):
        try:
            flush_single_candle(security_id)
        except Exception as e:
            conn.rollback()
            print("❌ Final flush error:", e)


# =========================
# RUN LOOP
# =========================

def run_ws():
    global WS_APP

    while RUNNING:
        try:
            ws_url = build_ws_url(TOKEN, CLIENT_ID)

            print("\n🚀 Connecting to Dhan WS...")

            WS_APP = websocket.WebSocketApp(
                ws_url,
                on_message=on_message,
                on_open=on_open,
                on_close=on_close,
                on_error=on_error,
            )

            WS_APP.run_forever(
                ping_interval=20,
                ping_timeout=10,
            )

        except Exception as e:
            print("⚠️ WS loop error:", e)

        if RUNNING:
            print("🔁 Reconnecting in 5 seconds...")
            time.sleep(5)

# =========================
# START
# =========================

if __name__ == "__main__":
    print("🔥 STARTING DHAN WS ENGINE — E DRIVE PRO SAFE")
    run_ws()
