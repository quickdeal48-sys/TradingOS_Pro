import pandas as pd
from core.db import get_connection
from utils.symbol_utils import get_symbol_map

# =========================
# CONFIG
# =========================
TRAILING_TRIGGER_PCT = 0.02
TRAILING_SL_PCT = 0.01
SCORE_EXIT_THRESHOLD = 0.50


# =========================
# FETCH DATA
# =========================
def fetch_positions(conn):
    return pd.read_sql("""
        SELECT *
        FROM trading_os_pro.positions
    """, conn)


def fetch_latest_prices(conn):
    return pd.read_sql("""
        SELECT DISTINCT ON (instrument_key)
            instrument_key,
            price
        FROM trading_os_pro.feature_intraday
        ORDER BY instrument_key, ts DESC
    """, conn)


def fetch_latest_scores(conn):
    return pd.read_sql("""
        SELECT DISTINCT ON (instrument_key)
            instrument_key,
            score
        FROM trading_os_pro.signals
        ORDER BY instrument_key, ts DESC
    """, conn)


# =========================
# EXIT LOGIC
# =========================
def should_exit(position, current_price, score):
    entry = float(position["avg_price"])
    side = position["side"]

    stop_loss = float(position.get("stop_loss", entry * 0.98))
    target = float(position.get("target_price", entry * 1.02))

    # 🔥 Calculate PnL %
    if side == "LONG":
        pnl_pct = (current_price - entry) / entry
    else:
        pnl_pct = (entry - current_price) / entry

    # =========================
    # STOP LOSS / TARGET
    # =========================
    if side == "LONG":
        if current_price <= stop_loss:
            return True, "STOP_LOSS", None

        if current_price >= target:
            return True, "TARGET", None

        if pnl_pct >= TRAILING_TRIGGER_PCT:
            new_sl = current_price * (1 - TRAILING_SL_PCT)
            return False, "TRAIL", new_sl

    else:
        if current_price >= stop_loss:
            return True, "STOP_LOSS", None

        if current_price <= target:
            return True, "TARGET", None

        if pnl_pct >= TRAILING_TRIGGER_PCT:
            new_sl = current_price * (1 + TRAILING_SL_PCT)
            return False, "TRAIL", new_sl

    # =========================
    # 🔥 NEW: SMART WEAK SIGNAL LOGIC
    # =========================
    if score is not None and score < SCORE_EXIT_THRESHOLD:

        # If in profit → trail instead of exit
        if pnl_pct > 0.01:
            if side == "LONG":
                new_sl = current_price * (1 - TRAILING_SL_PCT)
            else:
                new_sl = current_price * (1 + TRAILING_SL_PCT)

            return False, "TRAIL", new_sl

        # Otherwise exit
        return True, "WEAK_SIGNAL", None

    return False, None, None


# =========================
# UPDATE TRAILING SL
# =========================
def update_trailing_sl(conn, instrument, new_sl, symbol):
    cur = conn.cursor()

    cur.execute("""
        UPDATE trading_os_pro.positions
        SET stop_loss = %s
        WHERE instrument_key = %s
    """, (new_sl, instrument))

    conn.commit()
    cur.close()

    print(f"🔄 TRAIL SL UPDATED: {symbol} → {round(new_sl,2)}")


# =========================
# CLOSE POSITION + LOG P&L
# =========================
def close_position(conn, pos, price, reason, symbol, name):
    cur = conn.cursor()

    instrument = pos["instrument_key"]
    side = pos["side"]
    qty = int(pos["qty"])
    entry = float(pos["avg_price"])
    entry_ts = pos.get("ts", None)

    exit_side = "SELL" if side == "LONG" else "BUY"

    # P&L
    if side == "LONG":
        pnl = (price - entry) * qty
        pnl_pct = (price - entry) / entry * 100
    else:
        pnl = (entry - price) * qty
        pnl_pct = (entry - price) / entry * 100

    # Insert exit order
    cur.execute("""
        INSERT INTO trading_os_pro.orders
        (instrument_key, side, price, qty, status, ts)
        VALUES (%s, %s, %s, %s, %s, NOW())
    """, (
        instrument,
        exit_side,
        price,
        qty,
        "CLOSED"
    ))

    # Insert trade outcome
    cur.execute("""
        INSERT INTO trading_os_pro.trade_outcomes
        (instrument_key, symbol, name, side, qty,
         entry_price, exit_price, pnl, pnl_pct,
         exit_reason, entry_ts, exit_ts)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,NOW())
    """, (
        instrument, symbol, name, side, qty,
        entry, price, pnl, pnl_pct,
        reason, entry_ts
    ))

    # Delete position
    cur.execute("""
        DELETE FROM trading_os_pro.positions
        WHERE instrument_key = %s
    """, (instrument,))

    conn.commit()
    cur.close()

    print(
        f"❌ EXIT: {symbol} @ {price} | {name} "
        f"| P&L={round(pnl,2)} ({round(pnl_pct,2)}%) | Reason={reason}"
    )


# =========================
# MAIN
# =========================
def main():
    print("🛡️ Running smart exit engine (enhanced)...")

    conn = get_connection()

    positions = fetch_positions(conn)

    if positions.empty:
        print("ℹ️ No open positions")
        conn.close()
        return

    prices = fetch_latest_prices(conn)
    scores = fetch_latest_scores(conn)

    symbol_map, name_map = get_symbol_map(conn)

    price_map = dict(zip(prices["instrument_key"], prices["price"]))
    score_map = dict(zip(scores["instrument_key"], scores["score"]))

    exits = 0

    for _, pos in positions.iterrows():
        instrument = pos["instrument_key"]

        symbol = symbol_map.get(instrument, instrument)
        name = name_map.get(instrument, "")

        current_price = price_map.get(instrument)
        score = score_map.get(instrument)

        if current_price is None:
            continue

        exit_flag, reason, trail_sl = should_exit(pos, current_price, score)

        if exit_flag:
            close_position(conn, pos, current_price, reason, symbol, name)
            exits += 1

        elif reason == "TRAIL" and trail_sl is not None:
            update_trailing_sl(conn, instrument, trail_sl, symbol)

    print(f"✅ Positions closed: {exits}")

    conn.close()


if __name__ == "__main__":
    main()
