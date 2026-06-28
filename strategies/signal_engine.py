# ============================================
# SIMPLE SIGNAL ENGINE (PAPER MODE)
# Breakout + Cooldown + One-position rule
# ============================================

import time

# ---- Config ----
COOLDOWN_SEC = 120          # don’t repeat same symbol quickly
MAX_POS_PER_SYMBOL = 1      # avoid duplicates

# ---- State ----
_last_signal_ts = {}        # {symbol: last_time}
_positions = {}             # {symbol: net_qty}


def _can_fire(symbol):
    now = time.time()
    last = _last_signal_ts.get(symbol, 0)
    if now - last < COOLDOWN_SEC:
        return False
    return True


def _mark_fired(symbol):
    _last_signal_ts[symbol] = time.time()


def _pos(symbol):
    return _positions.get(symbol, 0)


def _update_pos(symbol, side, qty):
    cur = _positions.get(symbol, 0)
    if side == "BUY":
        cur += qty
    else:
        cur -= qty
    _positions[symbol] = cur


# --------------------------------------------
# MOCK MARKET DATA (replace later with LTP)
# --------------------------------------------
def get_market_snapshot():
    """
    Replace this with your live LTP feed later.
    For now, returns simple changing prices.
    """
    t = int(time.time()) % 10

    data = {
        "TCS": {"ltp": 3500 + (t * 2), "ref": 3510},
        "INFY": {"ltp": 1500 + (t * 1), "ref": 1505},
    }
    return data


# --------------------------------------------
# SIGNAL LOGIC
# --------------------------------------------
def generate_signals():
    """
    Returns a list of signals:
    [{"symbol":..., "side":..., "price":..., "qty":...}, ...]
    """
    signals = []
    snap = get_market_snapshot()

    for symbol, d in snap.items():
        ltp = d["ltp"]
        ref = d["ref"]

        # ---- BUY breakout ----
        if ltp > ref:
            if _pos(symbol) < MAX_POS_PER_SYMBOL and _can_fire(symbol):
                signals.append({
                    "symbol": symbol,
                    "side": "BUY",
                    "price": ltp,
                    "qty": 10 if symbol == "TCS" else 5
                })
                _mark_fired(symbol)
                _update_pos(symbol, "BUY", 10 if symbol == "TCS" else 5)

        # ---- SELL exit (simple mean revert) ----
        elif ltp < ref and _pos(symbol) > 0:
            if _can_fire(symbol):
                qty = 10 if symbol == "TCS" else 5
                signals.append({
                    "symbol": symbol,
                    "side": "SELL",
                    "price": ltp,
                    "qty": qty
                })
                _mark_fired(symbol)
                _update_pos(symbol, "SELL", qty)

    return signals
