import pandas as pd
from core.db import get_connection

# =========================
# CONFIG
# =========================
MIN_TRADES_THRESHOLD = 5


# =========================
# LOAD DATA
# =========================
def load_trade_outcomes(conn):
    return pd.read_sql("""
        SELECT *
        FROM trading_os_pro.trade_outcomes
    """, conn)


# =========================
# LEARN SCORE THRESHOLD
# =========================
def learn_score_threshold(df):
    if df.empty:
        return 0.54  # fallback

    df["score_bucket"] = df["pnl_pct"].round(0)

    score_perf = df.groupby("score_bucket")["pnl"].mean().reset_index()

    # keep only profitable buckets
    profitable = score_perf[score_perf["pnl"] > 0]

    if profitable.empty:
        return 0.54

    best_bucket = profitable["score_bucket"].max()

    return max(0.50, min(0.65, best_bucket / 100))


# =========================
# LEARN BAD SYMBOLS
# =========================
def learn_bad_symbols(df):
    symbol_perf = df.groupby("symbol").agg({
        "pnl": "sum",
        "symbol": "count"
    }).rename(columns={"symbol": "trades"}).reset_index()

    # Only consider symbols with enough trades
    symbol_perf = symbol_perf[symbol_perf["trades"] >= MIN_TRADES_THRESHOLD]

    bad_symbols = symbol_perf[symbol_perf["pnl"] < 0]["symbol"].tolist()

    return bad_symbols


# =========================
# SAVE CONFIG
# =========================
def save_config(conn, min_score, bad_symbols):
    cur = conn.cursor()

    cur.execute("""
        INSERT INTO trading_os_pro.strategy_config
        (min_score, blocked_symbols)
        VALUES (%s, %s)
    """, (min_score, bad_symbols))

    conn.commit()
    cur.close()


# =========================
# MAIN
# =========================
def main():
    print("🧠 Running auto-learning engine...")

    conn = get_connection()

    df = load_trade_outcomes(conn)

    if df.empty:
        print("❌ No trade data available")
        conn.close()
        return

    # Learn parameters
    min_score = learn_score_threshold(df)
    bad_symbols = learn_bad_symbols(df)

    # Save
    save_config(conn, min_score, bad_symbols)

    print(f"✅ Learned MIN_SCORE: {min_score}")
    print(f"🚫 Blocked Symbols: {bad_symbols[:10]}")

    conn.close()


if __name__ == "__main__":
    main()
