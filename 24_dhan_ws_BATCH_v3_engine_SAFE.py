# =========================================================
# DHAN WS — 2192 STOCKS + CANDLE + DB (CORRECTED ORIGINAL LONG ENGINE)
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

import sys

sys.path.append(r"E:\Trading\TradingOS_Pro\ingestion")

import sys

sys.path.append("/mnt/e/Trading/TradingOS_Pro/ingestion")

from load_dhan_env import load_dhan_config
# =========================
# GLOBALS
# =========================
RUNNING = True
WS_APP = None
candles = {}
prev_close_map = {}
packet_counter = 0
quote_counter = 0
last_flush_minute = None
bad_ts_counter = 0
last_quote_fingerprint = {}

# =========================
# CONFIG
# =========================
CONFIG_PATH = "/mnt/c/Users/ATUL DESAI/DhanToken/dhan.env"
DATA_FILE = "/mnt/c/Trading/Config/FINAL_DHAN_READY.csv"
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,   # ✅ corrected as confirmed in your PowerShell psql test
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123"   # <-- put your real password
}

CHUNK_SIZE = 100
SLEEP_BETWEEN_SUBSCRIBE = 0.5

RAW_PACKET_LOG_EVERY = 200
QUOTE_LOG_EVERY = 50
MAX_BAD_TS_LOGS = 100

IST = ZoneInfo("Asia/Kolkata")
MARKET_OPEN = dtime(9, 15)
MARKET_CLOSE = dtime(15, 30)

print("📂 Using config:", CONFIG_PATH)

# =========================
# SAFE STOP HANDLER
# =========================
def stop_signal(sig, frame):
    global RUNNING, WS_APP
    print("\n🛑 Stopping engine safely...")
    RUNNING = False
    if WS_APP:
        try:
            WS_APP.close()
        except Exception:
            pass

signal.signal(signal.SIGINT, stop_signal)

# =========================
# LOAD CONFIG
# =========================
try:
    config = load_dhan_config(CONFIG_PATH)
except Exception as e:
    print("❌ Config load error:", e)
    sys.exit(1)

CLIENT_ID = (config.get("DHAN_CLIENT_ID") or "").strip()
TOKEN = (config.get("DHAN_ACCESS_TOKEN") or "").strip()

if not CLIENT_ID or not TOKEN:
    print("❌ Missing DHAN_CLIENT_ID or DHAN_ACCESS_TOKEN")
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
        r = requests.get(url, headers=headers, timeout=10)
        print("🔎 Token validation status:", r.status_code)
        if r.status_code != 200:
            print("REST RESPONSE:", r.text[:300])
        return r.status_code == 200
    except Exception as e:
        print("❌ Token validation error:", e)
        return False

if not validate_token(TOKEN, CLIENT_ID):
    print("❌ Invalid / expired token")
    sys.exit(1)

print("✅ Token validated")

# =========================
# BUILD WS URL
# =========================
def build_ws_url(token: str, client_id: str) -> str:
    return (
        "wss://api-feed.dhan.co"
        f"?version=2&token={quote_plus(token)}"
        f"&clientId={quote_plus(client_id)}&authType=2"
    )

# =========================
# LOAD INSTRUMENTS
# =========================
def load_security_ids() -> list[str]:
    try:
        df = pd.read_csv(DATA_FILE)

        if "security_id" not in df.columns:
            raise ValueError("security_id column not found in FINAL_DHAN_READY.csv")

        df = df[df["security_id"].notna()].copy()
        df["security_id"] = df["security_id"].astype(float).astype(int)
        df = df[df["security_id"] > 100]

        ids = df["security_id"].astype(str).drop_duplicates().tolist()
        print(f"📊 Total stocks loaded: {len(ids)}")
        return ids

    except Exception as e:
        print("❌ Instrument load error:", e)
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

    cur.execute("""
    CREATE TABLE IF NOT EXISTS trading_os.ohlc_1m(
        instrument_key TEXT NOT NULL,
        ts TIMESTAMPTZ NOT NULL,
        open DOUBLE PRECISION,
        high DOUBLE PRECISION,
        low DOUBLE PRECISION,
        close DOUBLE PRECISION,
        volume BIGINT,
        vwap DOUBLE PRECISION,
        source TEXT,
        PRIMARY KEY (instrument_key, ts)
    );
    """)
    conn.commit()

    cur.execute("""
    CREATE UNIQUE INDEX IF NOT EXISTS idx_ohlc_1m_unique_key_ts
    ON ohlc_1m (instrument_key, ts);
    """)
    conn.commit()

    cur.execute("""
    CREATE TABLE IF NOT EXISTS dhan_quote_state (
        instrument_key TEXT PRIMARY KEY,
        last_ts TIMESTAMPTZ,
        ltp DOUBLE PRECISION,
        ltq INTEGER,
        atp DOUBLE PRECISION,
        volume BIGINT,
        total_sell_qty BIGINT,
        total_buy_qty BIGINT,
        day_open DOUBLE PRECISION,
        day_close DOUBLE PRECISION,
        day_high DOUBLE PRECISION,
        day_low DOUBLE PRECISION,
        source TEXT
    );
    """)
    conn.commit()

except Exception as e:
    print("❌ DB setup error:", e)
    sys.exit(1)

# =========================
# HELPERS
# =========================
def now_ist() -> datetime:
    return datetime.now(IST)

def is_market_hours(ts_local: datetime) -> bool:
    # same day only
    if ts_local.date() != now_ist().date():
        return False

    t = ts_local.time()
    return MARKET_OPEN <= t <= MARKET_CLOSE

def get_valid_tick_dt(epoch_seconds: int | None) -> datetime:
    """
    Use exchange time only if it is:
    - non-zero
    - valid epoch
    - same day
    - not future by > 2 min
    - not stale by > 5 min
    Otherwise fallback to current IST system time.
    """
    global bad_ts_counter

    now_local = now_ist()

    try:
        if epoch_seconds and int(epoch_seconds) > 1000000000:
            dt = datetime.fromtimestamp(int(epoch_seconds), tz=timezone.utc).astimezone(IST)

            # reject future ticks
            if dt > now_local + timedelta(minutes=2):
                if bad_ts_counter < MAX_BAD_TS_LOGS:
                    print(f"🚫 FUTURE TICK REJECTED: {dt} > {now_local}")
                    bad_ts_counter += 1
                return now_local

            # reject stale ticks
            if (now_local - dt).total_seconds() > 300:
                if bad_ts_counter < MAX_BAD_TS_LOGS:
                    print(f"🚫 STALE TICK REJECTED: {dt}")
                    bad_ts_counter += 1
                return now_local

            return dt

    except Exception as e:
        if bad_ts_counter < MAX_BAD_TS_LOGS:
            print(f"⚠️ Timestamp parse error for epoch={epoch_seconds}: {e}")
            bad_ts_counter += 1

    if bad_ts_counter < MAX_BAD_TS_LOGS:
        print(f"⚠️ Invalid/missing LTT={epoch_seconds}; using system time fallback")
        bad_ts_counter += 1

    return now_local

def epoch_to_local_minute(epoch_seconds: int | None) -> datetime:
    dt = get_valid_tick_dt(epoch_seconds)
    return dt.replace(second=0, microsecond=0)

def quote_fingerprint(pkt: dict) -> tuple:
    return (
        pkt.get("security_id"),
        pkt.get("ltt"),
        round(float(pkt.get("ltp", 0.0)), 4),
        int(pkt.get("volume", 0)),
        int(pkt.get("ltq", 0)),
    )

def is_duplicate_quote(pkt: dict) -> bool:
    sec = pkt["security_id"]
    fp = quote_fingerprint(pkt)
    old = last_quote_fingerprint.get(sec)
    if old == fp:
        return True
    last_quote_fingerprint[sec] = fp
    return False

def flush_single_candle(security_id: str):
    c = candles.get(security_id)
    if not c:
        return

    # skip empty or meaningless candles
    if c["open"] is None or c["minute_ts"] is None:
        return

    # avoid storing ultra-weak zero-volume noise
    if c["volume"] == 0 and c["ltq_sum"] < 20:
        return

    try:
        cur.execute("""
            INSERT INTO trading_os.ohlc_1m
                (instrument_key, ts, open, high, low, close, volume, vwap, source)
            VALUES
                (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET
                open = EXCLUDED.open,
                high = GREATEST(ohlc_1m.high, EXCLUDED.high),
                low = LEAST(ohlc_1m.low, EXCLUDED.low),
                close = EXCLUDED.close,
                volume = GREATEST(ohlc_1m.volume, EXCLUDED.volume),
                source = EXCLUDED.source;
        """, (
            c["instrument_key"],
            c["minute_ts"],
            c["open"],
            c["high"],
            c["low"],
            c["close"],
            c["volume"],
            None,
            "dhan_ws",
        ))
        conn.commit()

        delta = c["buy_qty"] - c["sell_qty"]
        print(
            f"🕯️ Saved {security_id} @ {c['minute_ts']} "
            f"O={c['open']} H={c['high']} L={c['low']} C={c['close']} "
            f"VOL={c['volume']} LTQ_SUM={c['ltq_sum']} DELTA={delta}"
        )
    except Exception as e:
        conn.rollback()
        print("❌ DB insert/upsert error:", e)

def flush_candle_if_needed(security_id: str, new_minute: datetime):
    c = candles.get(security_id)
    if not c:
        return

    old_minute = c["minute_ts"]
    if old_minute == new_minute:
        return

    flush_single_candle(security_id)

def flush_all_closed_minutes(current_minute: datetime):
    for security_id, c in list(candles.items()):
        if c["minute_ts"] < current_minute:
            flush_single_candle(security_id)

def periodic_forced_flush():
    global last_flush_minute

    now_minute = now_ist().replace(second=0, microsecond=0)

    if last_flush_minute is None:
        last_flush_minute = now_minute
        return

    if now_minute > last_flush_minute:
        print(f"🧹 Periodic flush: {last_flush_minute} -> {now_minute}")
        flush_all_closed_minutes(now_minute)
        last_flush_minute = now_minute

def upsert_quote_state(
    instrument_key: str,
    ts_value,
    ltp: float,
    ltq: int,
    atp: float,
    volume: int,
    total_sell_qty: int,
    total_buy_qty: int,
    day_open: float,
    day_close: float,
    day_high: float,
    day_low: float,
):
    try:
        cur.execute("""
            INSERT INTO dhan_quote_state (
                instrument_key, last_ts, ltp, ltq, atp, volume,
                total_sell_qty, total_buy_qty, day_open, day_close, day_high, day_low, source
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (instrument_key)
            DO UPDATE SET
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
                source = EXCLUDED.source;
        """, (
            instrument_key, ts_value, ltp, ltq, atp, volume,
            total_sell_qty, total_buy_qty, day_open, day_close, day_high, day_low, "dhan_ws"
        ))
        conn.commit()
    except Exception as e:
        conn.rollback()
        print("❌ Quote state upsert error:", e)

def update_candle_from_quote(
    security_id: str,
    ltp: float,
    ltq: int,
    ltt: int,
    volume: int,
    total_sell_qty: int,
    total_buy_qty: int,
):
    instrument_key = f"DHAN|{security_id}"
    minute_ts = epoch_to_local_minute(ltt)

    if not is_market_hours(minute_ts):
        print(f"⏸️ Skipping out-of-session packet for {security_id} @ {minute_ts}")
        return

    if security_id not in candles:
        candles[security_id] = {
            "instrument_key": instrument_key,
            "open": ltp,
            "high": ltp,
            "low": ltp,
            "close": ltp,
            "volume_start": volume if volume and volume > 0 else 0,
            "volume_last": volume if volume and volume > 0 else 0,
            "volume": 0,
            "buy_qty": total_buy_qty if total_buy_qty is not None else 0,
            "sell_qty": total_sell_qty if total_sell_qty is not None else 0,
            "ltq_sum": ltq if ltq is not None else 0,
            "minute_ts": minute_ts,
        }
        return

    flush_candle_if_needed(security_id, minute_ts)
    c = candles[security_id]

    if c["minute_ts"] != minute_ts:
        candles[security_id] = {
            "instrument_key": instrument_key,
            "open": ltp,
            "high": ltp,
            "low": ltp,
            "close": ltp,
            "volume_start": volume if volume and volume > 0 else 0,
            "volume_last": volume if volume and volume > 0 else 0,
            "volume": 0,
            "buy_qty": total_buy_qty if total_buy_qty is not None else 0,
            "sell_qty": total_sell_qty if total_sell_qty is not None else 0,
            "ltq_sum": ltq if ltq is not None else 0,
            "minute_ts": minute_ts,
        }
        return

    c["high"] = max(c["high"], ltp)
    c["low"] = min(c["low"], ltp)
    c["close"] = ltp

    # safer volume accumulation
    if volume is not None and volume > 0:
        if volume >= c["volume_last"]:
            c["volume"] += (volume - c["volume_last"])
        else:
            print(f"⚠️ Volume reset detected for {security_id}: {volume} < {c['volume_last']}")
        c["volume_last"] = volume

    c["buy_qty"] = total_buy_qty if total_buy_qty is not None else c["buy_qty"]
    c["sell_qty"] = total_sell_qty if total_sell_qty is not None else c["sell_qty"]
    c["ltq_sum"] += ltq if ltq is not None else 0

# =========================
# BINARY DECODER
# =========================
def decode_packet(message: bytes):
    if len(message) < 8:
        return {"type": "short", "raw_len": len(message)}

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
            return {"type": "heartbeat", **base}

        if response_code == 52:
            payload_hex = message[8:].hex() if len(message) > 8 else ""
            return {"type": "subscription_ack", "payload_hex": payload_hex, **base}

        if response_code == 2 and len(message) >= 16:
            ltp = struct.unpack("<f", message[8:12])[0]
            ltt = struct.unpack("<I", message[12:16])[0]
            return {"type": "ticker", "ltp": ltp, "ltt": ltt, **base}

        if response_code == 6 and len(message) >= 16:
            prev_close = struct.unpack("<f", message[8:12])[0]
            prev_oi = struct.unpack("<I", message[12:16])[0]
            return {
                "type": "prev_close",
                "prev_close": prev_close,
                "prev_oi": prev_oi,
                **base
            }

        if response_code == 4 and len(message) >= 50:
            ltp = struct.unpack("<f", message[8:12])[0]
            ltq = struct.unpack("<H", message[12:14])[0]
            ltt = struct.unpack("<I", message[14:18])[0]
            atp = struct.unpack("<f", message[18:22])[0]
            volume = struct.unpack("<I", message[22:26])[0]
            total_sell_qty = struct.unpack("<I", message[26:30])[0]
            total_buy_qty = struct.unpack("<I", message[30:34])[0]
            day_open = struct.unpack("<f", message[34:38])[0]
            day_close = struct.unpack("<f", message[38:42])[0]
            day_high = struct.unpack("<f", message[42:46])[0]
            day_low = struct.unpack("<f", message[46:50])[0]

            return {
                "type": "quote",
                "ltp": ltp,
                "ltq": int(ltq),
                "ltt": int(ltt),
                "atp": atp,
                "volume": int(volume),
                "total_sell_qty": int(total_sell_qty),
                "total_buy_qty": int(total_buy_qty),
                "day_open": day_open,
                "day_close": day_close,
                "day_high": day_high,
                "day_low": day_low,
                **base
            }

        payload_hex = message[8:40].hex() if len(message) > 8 else ""
        return {"type": "unknown", "payload_hex": payload_hex, **base}

    except Exception as e:
        return {
            "type": "decode_error",
            "error": str(e),
            "raw_len": len(message),
            "first_32_hex": message[:32].hex(),
        }

# =========================
# WS HANDLERS
# =========================
def on_message(ws, message):
    global packet_counter, quote_counter
    packet_counter += 1

    try:
        periodic_forced_flush()

        if not isinstance(message, bytes):
            print("📨 TEXT:", message)
            return

        if packet_counter % RAW_PACKET_LOG_EVERY == 0:
            print(f"📦 RAW PACKET #{packet_counter} LEN={len(message)} FIRST16={message[:16].hex()}")

        pkt = decode_packet(message)

        if pkt["type"] == "subscription_ack":
            print("✅ SUB ACK:", pkt.get("payload_hex", "")[:120])
            return

        if pkt["type"] == "heartbeat":
            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print("💓 HEARTBEAT")
            return

        if pkt["type"] == "quote":
            if is_duplicate_quote(pkt):
                return

            quote_counter += 1

            instrument_key = f"DHAN|{pkt['security_id']}"
            ts_value = get_valid_tick_dt(pkt["ltt"])

            update_candle_from_quote(
                security_id=pkt["security_id"],
                ltp=pkt["ltp"],
                ltq=pkt["ltq"],
                ltt=pkt["ltt"],
                volume=pkt["volume"],
                total_sell_qty=pkt["total_sell_qty"],
                total_buy_qty=pkt["total_buy_qty"],
            )

            upsert_quote_state(
                instrument_key=instrument_key,
                ts_value=ts_value,
                ltp=pkt["ltp"],
                ltq=pkt["ltq"],
                atp=pkt["atp"],
                volume=pkt["volume"],
                total_sell_qty=pkt["total_sell_qty"],
                total_buy_qty=pkt["total_buy_qty"],
                day_open=pkt["day_open"],
                day_close=pkt["day_close"],
                day_high=pkt["day_high"],
                day_low=pkt["day_low"],
            )

            if quote_counter % QUOTE_LOG_EVERY == 0:
                delta = pkt["total_buy_qty"] - pkt["total_sell_qty"]
                print(
                    f"📊 QUOTE#{quote_counter} sec={pkt['security_id']} "
                    f"LTP={pkt['ltp']:.2f} LTQ={pkt['ltq']} VOL={pkt['volume']} "
                    f"DELTA={delta} TS={ts_value}"
                )
            return

        if pkt["type"] == "ticker":
            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print(f"📍 TICKER sec={pkt['security_id']} ltp={pkt['ltp']:.2f}")
            return

        if pkt["type"] == "prev_close":
            prev_close_map[pkt["security_id"]] = pkt["prev_close"]
            if packet_counter % RAW_PACKET_LOG_EVERY == 0:
                print(f"📘 PREV CLOSE sec={pkt['security_id']} prev_close={pkt['prev_close']:.2f}")
            return

        if pkt["type"] == "short":
            print("⚠️ SHORT PACKET:", pkt)
            return

        if pkt["type"] == "decode_error":
            print("⚠️ DECODE ERROR:", pkt)
            return

        print("❓ UNKNOWN PACKET:", pkt)

    except Exception as e:
        print("⚠️ Message error:", e)

def on_open(ws):
    print("🔗 WS Connected")

    for i, chunk in enumerate(instrument_chunks, start=1):
        if not RUNNING:
            print("🛑 Interrupted during subscription")
            ws.close()
            return

        subscribe_msg = {
            "RequestCode": 17,
            "InstrumentCount": len(chunk),
            "InstrumentList": [
                {"ExchangeSegment": "NSE_EQ", "SecurityId": k}
                for k in chunk
            ],
        }

        ws.send(json.dumps(subscribe_msg))
        print(f"📤 Sent chunk {i}/{len(instrument_chunks)} → {len(chunk)} instruments")
        time.sleep(SLEEP_BETWEEN_SUBSCRIBE)

    print(f"✅ ALL {len(instrument_keys)} STOCKS SUBSCRIBED")

def on_close(ws, code, msg):
    print("🔌 WS CLOSED", code, msg)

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
# RUN LOOP (AUTO-RECONNECT SAFE)
# =========================
def run_ws():
    global RUNNING, WS_APP

    while RUNNING:
        try:
            ws_url = build_ws_url(TOKEN, CLIENT_ID)

            print("\n🚀 Connecting to Dhan WS...")
            print("🌐 WS URL:", ws_url[:120] + "...")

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

        except KeyboardInterrupt:
            print("\n🛑 Manual stop received...")
            RUNNING = False
            break

        except Exception as e:
            print("⚠️ WS loop error:", e)

        if RUNNING:
            print("🔁 Reconnecting in 5 seconds...")
            time.sleep(5)

    print("🧹 Flushing in-memory candles before exit...")
    flush_all_candles_before_exit()

    try:
        if cur:
            cur.close()
        if conn:
            conn.close()
    except Exception:
        pass

    print("✅ Engine stopped cleanly")

# =========================
# START
# =========================
print("🔥 STARTING LIVE ENGINE (CORRECTED ORIGINAL LONG ENGINE)...")
run_ws()
