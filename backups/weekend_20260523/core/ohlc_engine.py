# ============================================
# REAL-TIME OHLC ENGINE
# Tick -> 1 minute OHLC candles
# ============================================

from datetime import datetime
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

ohlc_buffer = {}


def now_minute():
    return datetime.now(IST).replace(second=0, microsecond=0)


def process_tick(security_id, ltp, volume=0):
    try:
        security_id = str(security_id)
        ltp = float(ltp)

        try:
            volume = int(volume or 0)
        except Exception:
            volume = 0

        minute_ts = now_minute()
        key = (security_id, minute_ts)

        if key not in ohlc_buffer:
            ohlc_buffer[key] = {
                "instrument_key": f"DHAN|{security_id}",
                "security_id": security_id,
                "ts": minute_ts,
                "open": ltp,
                "high": ltp,
                "low": ltp,
                "close": ltp,
                "volume": volume,
                "tick_count": 1,
            }
        else:
            c = ohlc_buffer[key]
            c["high"] = max(c["high"], ltp)
            c["low"] = min(c["low"], ltp)
            c["close"] = ltp
            c["volume"] = max(c["volume"], volume)
            c["tick_count"] += 1

    except Exception as e:
        print("❌ process_tick error:", e)


def save_candle_to_db(candle):
    # DB insert will be added in next phase.
    print(
        f"🕯️ CANDLE {candle['instrument_key']} "
        f"{candle['ts']} "
        f"O={candle['open']} H={candle['high']} "
        f"L={candle['low']} C={candle['close']} "
        f"VOL={candle['volume']} TICKS={candle['tick_count']}"
    )


def flush_completed_candles():
    current_minute = now_minute()
    delete_keys = []

    for key, candle in list(ohlc_buffer.items()):
        _, candle_minute = key

        if candle_minute < current_minute:
            save_candle_to_db(candle)
            delete_keys.append(key)

    for key in delete_keys:
        del ohlc_buffer[key]
