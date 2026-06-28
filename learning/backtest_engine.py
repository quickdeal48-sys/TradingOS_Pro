import pandas as pd
from core.db import get_connection
from psycopg2.extras import execute_batch

# =========================
# CONFIG
# =========================
LOOKBACK_LIMIT = 300000
SL_PCT = 0.015
TARGET_PCT = 0.03


# =========================
# LOAD DATA
# =========================
def load_data(conn):
    return pd.read_sql(f"""
        SELECT instrument_key, ts, open, high, low, close
        FROM trading_os_pro.ohlc_1m
        WHERE ts >= '2020-01-01'
        AND ts <= NOW()
        ORDER BY ts ASC
        LIMIT {LOOKBACK_LIMIT}
    """, conn)


# =========================
# SIGNAL LOGIC
# =========================
def generate_signal(row):
    if row["close"] > row["open"]:
        return "LONG"
    elif row["close"] < row["open"]:
        return "SHORT"
    return None


# =========================
# BACKTEST CORE
# =========================
def run_backtest(df):
    trades = []

    for i in range(len(df) - 20):

        row = df.iloc[i]
        direction = generate_signal(row)

        if direction is None:
            continue

        entry_price = float(row["close"])

        if direction == "LONG":
            sl = entry_price * (1 - SL_PCT)
            tgt = entry_price * (1 + TARGET_PCT)
        else:
            sl = entry_price * (1 + SL_PCT)
            tgt = entry_price * (1 - TARGET_PCT)

        exit_price = None

        for j in range(i + 1, i + 20):

            future = df.iloc[j]

            if direction == "LONG":
                if float(future["low"]) <= sl:
                    exit_price = sl
                    break
                if float(future["high"]) >= tgt:
                    exit_price = tgt
                    break
            else:
                if float(future["high"]) >= sl:
                    exit_price = sl
                    break
                if float(future["low"]) <= tgt:
                    exit_price = tgt
                    break

        if exit_price is None:
            continue

        pnl = (
            exit_price - entry_price
            if direction == "LONG"
            else entry_price - exit_price
        )

        trades.append((
            str(row["instrument_key"]),
            direction,
            float(entry_price),
            float(exit_price),
            float(pnl),
            float(pnl / entry_price * 100),
            row["ts"]
        ))

    return trades


# =========================
# SAVE TO DB (BATCH INSERT)
# =========================
def save_trades(conn, trades):
    cur = conn.cursor()

    execute_batch(cur, """
        INSERT INTO trading_os_pro.trade_outcomes
        (instrument_key, side, entry_price, exit_price, pnl, pnl_pct, entry_ts, exit_ts)
        VALUES (%s,%s,%s,%s,%s,%s,%s,NOW())
    """, trades, page_size=1000)

    conn.commit()
    cur.close()


# =========================
# MAIN
# =========================
def main():
    print("🚀 Running backtest...")

    conn = get_connection()

    df = load_data(conn)
    print(f"📊 Loaded rows: {len(df)}")

    trades = run_backtest(df)
    print(f"📈 Generated trades: {len(trades)}")

    if not trades:
        print("❌ No trades generated")
        return

    save_trades(conn, trades)

    print("✅ Saved to trade_outcomes")

    conn.close()


if __name__ == "__main__":
    main()
