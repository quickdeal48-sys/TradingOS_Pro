# ============================================
# GLOBAL TICK STORE (shared in-process)
# ============================================

from collections import defaultdict

# latest tick per instrument_key
LATEST_TICKS = {}          # {instrument_key: {ltp, ts, volume, ...}}

# simple rolling store (optional)
TICK_HISTORY = defaultdict(list)  # {instrument_key: [ticks...]}

MAX_HISTORY = 200  # keep last N ticks per instrument


def update_tick(instrument_key, tick: dict):
    """
    tick must contain at least:
    { "ltp": float, "ts": int, "volume": int (optional) }
    """
    LATEST_TICKS[instrument_key] = tick

    hist = TICK_HISTORY[instrument_key]
    hist.append(tick)
    if len(hist) > MAX_HISTORY:
        hist.pop(0)


def get_latest_ticks():
    return LATEST_TICKS


def get_history(instrument_key):
    return TICK_HISTORY.get(instrument_key, [])
