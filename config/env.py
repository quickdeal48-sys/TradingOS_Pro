# =========================================================
# TradingOS Pro Environment Config (FINAL FIXED VERSION)
# =========================================================

from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo
import os

# =========================
# TIMEZONE (CRITICAL FIX)
# =========================
IST = ZoneInfo("Asia/Kolkata")

# =========================
# SESSION DETECTION
# =========================
def get_market_session():
    now = datetime.now(IST)   # 🔥 ALWAYS IST
    current_time = now.time()

    # Debug (you can remove later)
    print(f"🕒 IST TIME: {current_time}")

    if current_time < dtime(9, 15):
        return "PRE_MARKET"

    elif dtime(9, 15) <= current_time <= dtime(15, 30):
        return "LIVE"

    else:
        return "POST_MARKET"


# =========================
# MODE CONTROL
# =========================
def get_mode():
    """
    LIVE  → real trading flow (paper/live execution)
    REPLAY → historical simulation
    """

    # You can override via environment variable
    mode = os.getenv("TRADE_MODE", "LIVE").upper()

    if mode not in ["LIVE", "REPLAY"]:
        mode = "LIVE"

    return mode


# =========================
# OPTIONAL HELPERS
# =========================
def is_market_open():
    return get_market_session() == "LIVE"
