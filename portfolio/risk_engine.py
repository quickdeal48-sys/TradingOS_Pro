import pandas as pd
from core.db import get_connection

# =========================
# CONFIG
# =========================
TOTAL_CAPITAL = 100000

# 🔥 Increased for testing (you already have 7 positions)
MAX_POSITIONS = 10

MAX_CAPITAL_USAGE_PCT = 0.60
MAX_PER_TRADE_CAPITAL_PCT = 0.10

# 🔥 Balanced threshold
MIN_SCORE = 0.45


# =========================
# DATA FETCH
# =========================
def fetch_positions(conn):
    return pd.read_sql("""
        SELECT *
        FROM trading_os_pro.positions
    """, conn)


def fetch_prices(conn):
    return pd.read_sql("""
        SELECT DISTINCT ON (instrument_key)
            instrument_key,
            price,
            ts
        FROM trading_os_pro.feature_intraday
        ORDER BY instrument_key, ts DESC
    """, conn)


# =========================
# PORTFOLIO STATE
# =========================
def calculate_portfolio_state(positions, prices):

    if positions.empty:
        return {
            "used_capital": 0,
            "available_capital": TOTAL_CAPITAL,
            "open_positions": 0,
            "unrealized_pnl": 0,
            "risk_status": "OK"
        }

    price_map = dict(zip(prices["instrument_key"], prices["price"]))

    used_capital = 0
    unrealized_pnl = 0

    for _, row in positions.iterrows():
        instrument = row["instrument_key"]
        qty = float(row["qty"])
        entry = float(row["avg_price"])
        side = row["side"]

        current = float(price_map.get(instrument, entry))

        used_capital += entry * qty

        if side == "LONG":
            unrealized_pnl += (current - entry) * qty
        else:
            unrealized_pnl += (entry - current) * qty

    available_capital = TOTAL_CAPITAL - used_capital

    risk_status = "OK"

    if len(positions) >= MAX_POSITIONS:
        risk_status = "MAX_POSITIONS"
    elif used_capital > TOTAL_CAPITAL * MAX_CAPITAL_USAGE_PCT:
        risk_status = "MAX_CAPITAL"

    return {
        "used_capital": used_capital,
        "available_capital": available_capital,
        "open_positions": len(positions),
        "unrealized_pnl": unrealized_pnl,
        "risk_status": risk_status
    }


# =========================
# SIGNAL VALIDATION
# =========================
def validate_signal(signal, portfolio_state):

    if signal["score"] < MIN_SCORE:
        return False, "LOW_SCORE"

    if portfolio_state["open_positions"] >= MAX_POSITIONS:
        return False, "MAX_POSITIONS"

    if portfolio_state["used_capital"] > TOTAL_CAPITAL * MAX_CAPITAL_USAGE_PCT:
        return False, "MAX_CAPITAL"

    return True, "OK"


# =========================
# EXECUTOR APPROVAL (CRITICAL FIX)
# =========================
def approve_trade_for_executor(signal, portfolio_state, *args):
    """
    Safe handler for executor (handles wrong inputs)
    """

    # 🛑 Fix: if signal is not dict → reject safely
    if not isinstance(signal, dict):
        return False, "INVALID_SIGNAL"

    # Score check
    if signal.get("score", 0) < MIN_SCORE:
        return False, "LOW_SCORE"

    # Position limit
    if portfolio_state["open_positions"] >= MAX_POSITIONS:
        return False, "MAX_POSITIONS"

    # Capital limit
    if portfolio_state["used_capital"] > TOTAL_CAPITAL * MAX_CAPITAL_USAGE_PCT:
        return False, "MAX_CAPITAL"

    return True, "OK"
# =========================
# MAIN ENTRY
# =========================
def run_risk_engine():

    print("🧮 Running portfolio risk engine...")

    conn = get_connection()

    positions = fetch_positions(conn)
    prices = fetch_prices(conn)

    portfolio_state = calculate_portfolio_state(positions, prices)

    print("\n📊 PORTFOLIO STATUS")
    print("-----------------------------")
    print(f"Risk Status        : {portfolio_state['risk_status']}")
    print(f"Used Capital       : ₹{portfolio_state['used_capital']:.2f}")
    print(f"Available Capital  : ₹{portfolio_state['available_capital']:.2f}")
    print(f"Open Positions     : {portfolio_state['open_positions']}")
    print(f"Unrealized P&L     : ₹{portfolio_state['unrealized_pnl']:.2f}")

    conn.close()

    return portfolio_state


# =========================
# CLI RUN
# =========================
if __name__ == "__main__":
    run_risk_engine()
