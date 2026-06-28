import pandas as pd
import time
from core.db import get_connection
from alerts.telegram_smart import send_exit_alert

TRAIL_TRIGGER_PCT = 0.004     # +0.40%
TRAIL_DISTANCE_PCT = 0.003    # 0.30%
CHECK_INTERVAL = 5


# =========================
# FETCH POSITIONS
# =========================
def fetch_positions(conn):
    return pd.read_sql("""
        SELECT instrument_key, side, qty, avg_price, stop_loss, target_price
        FROM trading_os_pro.positions
    """, conn)


# =========================
# FETCH PRICE
# =========================
def fetch_price(conn, instrument):
    df = pd.read_sql("""
        SELECT ltp
        FROM trading_os_pro.dhan_quote_state
        WHERE instrument_key = %s
        LIMIT 1
    """, conn, params=(instrument,))

    if df.empty or df.iloc[0]["ltp"] is None:
        return None

    return float(df.iloc[0]["ltp"])


# =========================
# UPDATE TRAILING SL
# =========================
def update_trailing_sl(conn, instrument, new_sl):
    cur = conn.cursor()

    cur.execute("""
        UPDATE trading_os_pro.positions
        SET stop_loss = %s,
            last_update = NOW()
        WHERE instrument_key = %s
    """, (float(new_sl), instrument))

    conn.commit()
    cur.close()


# =========================
# CLOSE POSITION
# =========================
def close_position(conn, instrument, side, qty, entry_price, exit_price, reason):
    cur = conn.cursor()

    try:
        entry_price = float(entry_price)
        exit_price = float(exit_price)
        qty = int(qty)

        pnl = (exit_price - entry_price) * qty
        if side == "SHORT":
            pnl = -pnl

        pnl_pct = (pnl / (entry_price * qty)) * 100 if entry_price > 0 else 0

        # SAVE TRADE
        cur.execute("""
            INSERT INTO trading_os_pro.trade_outcomes
            (
                instrument_key,
                side,
                entry_price,
                exit_price,
                qty,
                pnl,
                pnl_pct,
                exit_reason,
                entry_ts
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,NOW())
        """, (
            instrument,
            side,
            entry_price,
            exit_price,
            qty,
            pnl,
            pnl_pct,
            reason
        ))

        # REMOVE POSITION
        cur.execute("""
            DELETE FROM trading_os_pro.positions
            WHERE instrument_key = %s
        """, (instrument,))

        conn.commit()
        cur.close()

        # =========================
        # TELEGRAM ALERT (AFTER COMMIT)
        # =========================
        send_exit_alert(
            instrument=instrument,
            pnl=pnl,
            exit_price=exit_price,
            reason=reason
        )

        print(f"🚪 EXIT: {instrument} | {reason} | PnL={pnl:.2f}")

    except Exception as e:
        conn.rollback()
        print(f"❌ Exit error: {instrument} → {e}")


# =========================
# POSITION MANAGEMENT
# =========================
def manage_position(conn, pos):
    instrument = pos["instrument_key"]
    side = pos["side"]
    qty = int(float(pos["qty"]))
    entry = float(pos["avg_price"])
    sl = float(pos["stop_loss"]) if pos["stop_loss"] else None
    target = float(pos["target_price"]) if pos["target_price"] else None

    price = fetch_price(conn, instrument)
    if price is None:
        return

    # =========================
    # LONG
    # =========================
    if side == "LONG":
        move_pct = (price - entry) / entry

        # TRAILING SL
        if move_pct >= TRAIL_TRIGGER_PCT:
            new_sl = price * (1 - TRAIL_DISTANCE_PCT)

            if sl is None or new_sl > sl:
                update_trailing_sl(conn, instrument, new_sl)
                print(f"🔄 TRAIL SL: {instrument} LONG → {new_sl:.2f}")

        # EXIT
        if sl and price <= sl:
            close_position(conn, instrument, side, qty, entry, price, "STOP_LOSS")
            return

        if target and price >= target:
            close_position(conn, instrument, side, qty, entry, price, "TARGET")
            return

    # =========================
    # SHORT
    # =========================
    elif side == "SHORT":
        move_pct = (entry - price) / entry

        # TRAILING SL
        if move_pct >= TRAIL_TRIGGER_PCT:
            new_sl = price * (1 + TRAIL_DISTANCE_PCT)

            if sl is None or new_sl < sl:
                update_trailing_sl(conn, instrument, new_sl)
                print(f"🔄 TRAIL SL: {instrument} SHORT → {new_sl:.2f}")

        # EXIT
        if sl and price >= sl:
            close_position(conn, instrument, side, qty, entry, price, "STOP_LOSS")
            return

        if target and price <= target:
            close_position(conn, instrument, side, qty, entry, price, "TARGET")
            return


# =========================
# MAIN LOOP
# =========================
def run():
    print("🚀 Exit Engine with Trailing SL started")

    while True:
        try:
            conn = get_connection()
            positions = fetch_positions(conn)

            if not positions.empty:
                for _, pos in positions.iterrows():
                    manage_position(conn, pos)
            else:
                print("📭 No open positions")

            conn.close()
            time.sleep(CHECK_INTERVAL)

        except Exception as e:
            print(f"⚠️ Engine error: {e}")
            time.sleep(5)


# =========================
# ENTRY POINT
# =========================
if __name__ == "__main__":
    run()
