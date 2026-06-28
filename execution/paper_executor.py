from alerts.telegram_smart import send_entry_alert
import pandas as pd
import time
from core.db import get_connection

# =========================
# CONFIG
# =========================
TOTAL_CAPITAL = 100000

MAX_TOTAL_EXPOSURE_PCT = 0.80     # max 80% capital deployed
MAX_POSITION_VALUE = 20000        # max capital per stock

MIN_ML_PROB = 0.40                # strict ML filter
MAX_POSITIONS = 10                # max open positions
MAX_TRADES_PER_CYCLE = 3          # max new trades per loop
COOLDOWN_MINUTES = 60             # no re-entry for 60 minutes

BASE_CAPITAL_PER_TRADE = 15000
LOOP_SLEEP_SECONDS = 15


# =========================
# FETCH UNIQUE HIGH-QUALITY SIGNALS
# =========================
def fetch_signals(conn):

    return pd.read_sql("""

        WITH ranked AS (

            SELECT
                s.instrument_key,
                s.ts,

                s.direction,

                COALESCE(
                    s.strength,
                    ss.final_score,
                    0.5
                ) AS ml_prob,

                s.price,

                ROW_NUMBER() OVER (
                    PARTITION BY s.instrument_key
                    ORDER BY
                        COALESCE(
                            s.strength,
                            ss.final_score,
                            0.5
                        ) DESC,

                        s.ts DESC
                ) AS rn

            FROM trading_os_pro.signals s

            LEFT JOIN trading_os_pro.signal_scores ss
                ON s.instrument_key = ss.instrument_key
               AND s.ts = ss.ts

            WHERE s.created_at >= NOW() - INTERVAL '1 day'
        )

        SELECT
            instrument_key,
            ts,
            direction,
            ml_prob,
            price

        FROM ranked

        WHERE rn = 1
          AND ml_prob >= %s

        ORDER BY
            ml_prob DESC,
            ts DESC

        LIMIT 20

    """, conn, params=(MIN_ML_PROB,))

# =========================
# FETCH CURRENT PRICE
# =========================
def fetch_price(conn, instrument):

    df = pd.read_sql("""
        SELECT price
        FROM trading_os_pro.feature_intraday
        WHERE instrument_key = %s
        ORDER BY ts DESC
        LIMIT 1
    """, conn, params=(instrument,))

    if df.empty:
        return None

    return float(df.iloc[0]["price"])
    if df.empty or df.iloc[0]["ltp"] is None:
        return None

    return float(df.iloc[0]["ltp"])


# =========================
# FETCH OHLC FOR ATR
# =========================
def fetch_ohlc(conn, instrument):

    return pd.read_sql("""
        SELECT
            o.high,
            o.low
        FROM public.ohlc_intraday o
        JOIN research.instrument_symbol_map m
          ON o.symbol = m.symbol
        WHERE m.instrument_key = %s
          AND o.interval = '1m'
        ORDER BY o.ts DESC
        LIMIT 20
    """, conn, params=(instrument,))


def calculate_atr(df):
    if df.empty or len(df) < 5:
        return None

    df = df.copy()
    df["range"] = df["high"].astype(float) - df["low"].astype(float)
    atr = df["range"].mean()

    if pd.isna(atr) or atr <= 0:
        return None

    return float(atr)


# =========================
# POSITION / RISK CHECKS
# =========================
def get_open_positions_count(conn):
    df = pd.read_sql("""
        SELECT COUNT(*) AS open_positions
        FROM trading_os_pro.positions
    """, conn)

    return int(df.iloc[0]["open_positions"])


def get_capital_used(conn):
    df = pd.read_sql("""
        SELECT COALESCE(SUM(qty * avg_price), 0) AS capital_used
        FROM trading_os_pro.positions
    """, conn)

    return float(df.iloc[0]["capital_used"])


def already_holding(conn, instrument):
    df = pd.read_sql("""
        SELECT 1
        FROM trading_os_pro.positions
        WHERE instrument_key = %s
        LIMIT 1
    """, conn, params=(instrument,))

    return not df.empty


# =========================
# COOLDOWN
# =========================
def is_in_cooldown(conn, instrument):
    df = pd.read_sql("""
        SELECT 1
        FROM trading_os_pro.trade_cooldown
        WHERE instrument_key = %s
          AND last_trade_ts > NOW() - (%s || ' minutes')::interval
        LIMIT 1
    """, conn, params=(instrument, COOLDOWN_MINUTES))

    return not df.empty


# =========================
# ML CAPITAL ALLOCATION
# =========================
def calculate_ml_allocation(ml_prob):

    ml_prob = float(ml_prob)

    if ml_prob >= 0.45:
        return BASE_CAPITAL_PER_TRADE

    elif ml_prob >= 0.40:
        return BASE_CAPITAL_PER_TRADE * 0.75

    else:
        return 0


def calculate_dynamic_qty(conn, price, ml_prob):
    price = float(price)

    if price <= 0:
        return 0

    capital_used = get_capital_used(conn)
    max_total_exposure = TOTAL_CAPITAL * MAX_TOTAL_EXPOSURE_PCT
    available_capital = max_total_exposure - capital_used

    if available_capital <= 0:
        print("⛔ Capital exposure limit reached")
        return 0

    allocation = calculate_ml_allocation(ml_prob)

    allocation = min(
        allocation,
        MAX_POSITION_VALUE,
        available_capital
    )

    qty = int(allocation / price)

    if qty <= 0:
        return 0

    return qty


# =========================
# PLACE PAPER ORDER
# =========================
def place_order(conn, instrument, side, price, qty, sl, target, ml_prob):
    cur = conn.cursor()

    instrument = str(instrument)
    side = str(side)
    price = float(price)
    qty = int(qty)
    sl = float(sl)
    target = float(target)
    ml_prob = float(ml_prob)

    try:
        # ORDER LOG
        cur.execute("""
            INSERT INTO trading_os_pro.orders
            (instrument_key, side, price, qty, status, stop_loss, target_price, ts)
            VALUES (%s,%s,%s,%s,'FILLED',%s,%s,NOW())
        """, (instrument, side, price, qty, sl, target))

        # POSITION UPDATE
        cur.execute("""
            INSERT INTO trading_os_pro.positions
            (instrument_key, side, avg_price, qty, stop_loss, target_price)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (instrument_key)
            DO UPDATE SET
                side = EXCLUDED.side,
                avg_price = EXCLUDED.avg_price,
                qty = EXCLUDED.qty,
                stop_loss = EXCLUDED.stop_loss,
                target_price = EXCLUDED.target_price,
                last_update = NOW()
        """, (instrument, side, price, qty, sl, target))

        # COOLDOWN UPDATE
        cur.execute("""
            INSERT INTO trading_os_pro.trade_cooldown
            (instrument_key, last_trade_ts)
            VALUES (%s, NOW())
            ON CONFLICT (instrument_key)
            DO UPDATE SET last_trade_ts = EXCLUDED.last_trade_ts
        """, (instrument,))

        conn.commit()

        # TELEGRAM ALERT AFTER DB SUCCESS
        send_entry_alert(
            instrument=instrument,
            side=side,
            price=price,
            qty=qty,
            sl=sl,
            target=target,
            ml_prob=ml_prob
        )

        return True

    except Exception as e:
        conn.rollback()
        print(f"❌ Trade failed: {instrument} → {e}")
        return False

    finally:
        cur.close()


# =========================
# MAIN
# =========================
def main():
    print("⚡ Running ML capital-allocation paper executor...")

    conn = get_connection()

    open_positions = get_open_positions_count(conn)
    available_slots = max(0, MAX_POSITIONS - open_positions)
    capital_used = get_capital_used(conn)
    max_total_exposure = TOTAL_CAPITAL * MAX_TOTAL_EXPOSURE_PCT
    available_capital = max_total_exposure - capital_used

    signals = fetch_signals(conn)

    print("\n📊 PORTFOLIO STATUS")
    print("-----------------------------")
    print(f"Open Positions       : {open_positions}")
    print(f"Available Slots      : {available_slots}")
    print(f"Capital Used         : ₹{capital_used:,.2f}")
    print(f"Available Capital    : ₹{available_capital:,.2f}")
    print(f"Signals Fetched      : {len(signals)}")
    print(f"ML Threshold         : {MIN_ML_PROB}")
    print(f"Cooldown Minutes     : {COOLDOWN_MINUTES}")

    if available_slots <= 0:
        print("⛔ Max positions reached")
        conn.close()
        return

    if available_capital <= 0:
        print("⛔ Capital limit reached")
        conn.close()
        return

    if signals.empty:
        print("📭 No high-quality signals")
        conn.close()
        return

    max_allowed_now = min(MAX_TRADES_PER_CYCLE, available_slots)
    executed = 0

    for _, row in signals.iterrows():

        if executed >= max_allowed_now:
            print("⛔ Max new trades per cycle reached")
            break

        instrument = str(row["instrument_key"])
        side = str(row["direction"])
        ml_prob = float(row["ml_prob"])

        if ml_prob < MIN_ML_PROB:
            continue

        if already_holding(conn, instrument):
            print(f"⏭️ Already holding: {instrument}")
            continue

        if is_in_cooldown(conn, instrument):
            print(f"⏳ Cooldown: {instrument}")
            continue

        price = fetch_price(conn, instrument)
        if price is None:
            print(f"❌ No LTP: {instrument}")
            continue

        ohlc = fetch_ohlc(conn, instrument)
        atr = calculate_atr(ohlc)

        if atr is None:
            print(f"❌ ATR fail: {instrument}")
            continue

        if side == "LONG":
            sl = price - atr
            target = price + (2 * atr)
        elif side == "SHORT":
            sl = price + atr
            target = price - (2 * atr)
        else:
            print(f"❌ Invalid side: {side}")
            continue

        qty = calculate_dynamic_qty(conn, price, ml_prob)

        if qty <= 0:
            print(f"❌ Qty zero / capital blocked: {instrument}")
            continue

        success = place_order(conn, instrument, side, price, qty, sl, target, ml_prob)

        if success:
            executed += 1
            print(
                f"✅ TRADE {executed}: {instrument} | {side} | "
                f"ML={ml_prob:.2f} | Price={price:.2f} | Qty={qty} | "
                f"SL={sl:.2f} | Target={target:.2f}"
            )

    print(f"✅ Cycle complete. New trades executed: {executed}")

    conn.close()


# =========================
# LOOP
# =========================
if __name__ == "__main__":
    while True:
        try:
            main()
            time.sleep(LOOP_SLEEP_SECONDS)

        except KeyboardInterrupt:
            print("🛑 Paper executor stopped manually")
            break

        except Exception as e:
            print(f"⚠️ Executor error: {e}")
            time.sleep(5)
