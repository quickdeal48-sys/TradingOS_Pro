import pandas as pd
import psycopg2

# =========================
# DB CONFIG
# =========================
DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

# =========================
# FETCH FEATURES
# =========================
def fetch_features():
    conn = psycopg2.connect(**DB_CONFIG)

    query = """
    WITH latest AS (
        SELECT
            instrument_key,
            symbol,
            ts,
            price,
            vwap,
            rsi,
            volume,
            avg_volume,
            ROW_NUMBER() OVER (
                PARTITION BY instrument_key
                ORDER BY ts DESC
            ) rn
        FROM trading_os_pro.feature_intraday
    )
    SELECT
        instrument_key,
        symbol,
        ts,
        price,
        vwap,
        rsi,
        volume,
        avg_volume
    FROM latest
    WHERE rn = 1;
    """

    df = pd.read_sql(query, conn)
    conn.close()
    return df


# =========================
# GENERATE + RANK SIGNALS
# =========================
def generate_signals(df):
    rows = []

    BREAKOUT_PCT = 0.00025   # mild filter
    MIN_SCORE = 0.45         # keep loose, ranking will handle quality
    TOP_N = 40               # 🎯 final number of signals you want

    for _, row in df.iterrows():
        price = row.get("price")
        vwap = row.get("vwap")
        rsi = row.get("rsi")
        avg_volume = row.get("avg_volume", 0)

        if avg_volume is None:
            continue

        turnover = float(price) * float(avg_volume)

        if turnover < 500000:
            continue


        if price is None or vwap is None:
            continue

        direction = None

        if price > vwap * (1 + BREAKOUT_PCT):
            direction = "LONG"
        elif price < vwap * (1 - BREAKOUT_PCT):
            direction = "SHORT"

        if direction is None:
            continue

        # base score
        score = 0.5

        if rsi is not None:
            if direction == "LONG":
                score += (rsi - 50) / 100
            else:
                score += (50 - rsi) / 100

        score = max(0, min(score, 1))

        if score < MIN_SCORE:
            continue

        rows.append({
            "instrument_key": row["instrument_key"],
            "ts": row["ts"],
            "direction": direction,
            "score": score
        })

    if not rows:
        return []

    df_sig = pd.DataFrame(rows)

    # 🎯 RANK: take strongest signals only
    df_sig = df_sig.sort_values(by="score", ascending=False)

    # remove duplicates per instrument (keep best one)
    df_sig = df_sig.drop_duplicates(subset=["instrument_key"])

    # take top N
    df_sig = df_sig.head(TOP_N)

    return df_sig.to_dict("records")


# =========================
# SAVE SIGNALS
# =========================
def save_signals(signals):
    conn = psycopg2.connect(**DB_CONFIG)
    cur = conn.cursor()

    inserted = 0

    for s in signals:
        cur.execute("""
            INSERT INTO trading_os_pro.signals
            (instrument_key, ts, direction, score)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT DO NOTHING;
        """, (
            s["instrument_key"],
            s["ts"],
            s["direction"],
            s["score"]
        ))
        inserted += 1

    conn.commit()
    cur.close()
    conn.close()

    print(f"✅ Inserted {inserted} signals")


# =========================
# MAIN
# =========================
if __name__ == "__main__":
    print("🚀 Running breakout strategy (Top-N mode)...")

    df = fetch_features()
    print(f"📊 Rows fetched: {len(df)}")

    signals = generate_signals(df)
    print(f"📡 Signals generated (final): {len(signals)}")

    save_signals(signals)
