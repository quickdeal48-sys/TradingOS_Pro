# ============================================
# EXECUTION WORKER (SIGNAL-DRIVEN, PAPER MODE)
# ============================================

import time
from infra.telegram_alerts import send_telegram_message
from strategies.signal_engine import generate_signals

# =========================
# CONFIG
# =========================
TRADE_MODE = "paper"   # keep paper for safety

# =========================
# STATE
# =========================
trades = []
positions = {}

# =========================
# P&L ENGINE
# =========================
def record_trade(symbol, side, price, qty):
    global trades, positions

    trades.append({
        "symbol": symbol,
        "side": side,
        "price": price,
        "qty": qty
    })

    if symbol not in positions:
        positions[symbol] = 0

    if side == "BUY":
        positions[symbol] += qty
    else:
        positions[symbol] -= qty


def calculate_pnl():
    pnl = 0
    for t in trades:
        if t["side"] == "BUY":
            pnl -= t["price"] * t["qty"]
        else:
            pnl += t["price"] * t["qty"]
    return pnl


# =========================
# EXECUTION FUNCTION
# =========================
def execute_trade(symbol, side, price, qty):
    print(f"EXECUTING: {symbol} {side} {qty} @ {price}")

    record_trade(symbol, side, price, qty)

    pnl = calculate_pnl()

    send_telegram_message(
        f"📊 PAPER TRADE\n"
        f"{symbol} {side}\n"
        f"Qty: {qty} @ {price}\n"
        f"💰 P&L: {pnl:.2f}"
    )


# =========================
# MAIN LOOP (SIGNAL MODE)
# =========================
def run():
    send_telegram_message("🟢 Execution Worker Started (Signal Mode)")

    while True:
        try:
            signals = generate_signals()

            if signals:
                for s in signals:
                    execute_trade(
                        s["symbol"],
                        s["side"],
                        s["price"],
                        s["qty"]
                    )
            else:
                print("No signal...")

            # scan interval
            time.sleep(10)

        except Exception as e:
            send_telegram_message(f"❌ Execution error:\n{e}")
            time.sleep(5)


# =========================
# ENTRY POINT
# =========================
if __name__ == "__main__":
    run()
