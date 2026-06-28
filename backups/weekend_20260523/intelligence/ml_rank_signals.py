import pandas as pd
import joblib
from core.db import get_connection

MODEL_PATH = "learning/win_model.pkl"


# =========================
# LOAD MODEL
# =========================
def load_model():
    return joblib.load(MODEL_PATH)


# =========================
# FETCH SIGNALS + FEATURES (FIXED)
# =========================
def fetch_signals(conn):
    return pd.read_sql("""
        SELECT 
            s.instrument_key,
            s.ts,
            s.direction,

            f.price,
            f.rsi,
            f.vwap,
            f.volume,
            f.avg_volume

        FROM trading_os_pro.signals s

        JOIN trading_os_pro.feature_intraday f
        ON s.instrument_key = f.instrument_key
        AND date_trunc('minute', s.ts) = f.ts

        ORDER BY s.ts DESC
        LIMIT 1000
    """, conn)


# =========================
# BUILD FEATURES (MATCH TRAINING)
# =========================
def build_features(df):
    df = df.copy()

    df["is_long"] = (df["direction"] == "LONG").astype(int)

    df["price_vs_vwap"] = df["price"] / (df["vwap"] + 1e-6)
    df["volume_strength"] = df["volume"] / (df["avg_volume"] + 1e-6)

    df = df.dropna()

    X = df[["is_long", "rsi", "price_vs_vwap", "volume_strength"]]

    return X, df


# =========================
# SAVE SCORES
# =========================
def save_scores(conn, df):
    cur = conn.cursor()

    for _, row in df.iterrows():
        cur.execute("""
            INSERT INTO trading_os_pro.signal_scores
            (instrument_key, ts, final_score)
            VALUES (%s, %s, %s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET final_score = EXCLUDED.final_score
        """, (
            row["instrument_key"],
            row["ts"],
            float(row["ml_prob"])
        ))

    conn.commit()
    cur.close()


# =========================
# MAIN
# =========================
def main():
    print("🧠 Running ML signal ranking (advanced)...")

    conn = get_connection()
    model = load_model()

    df = fetch_signals(conn)
    print(f"📊 Signals loaded: {len(df)}")

    X, df = build_features(df)

    # Predict probabilities
    probs = model.predict_proba(X)[:, 1]
    df = df.iloc[:len(probs)]
    df["ml_prob"] = probs

    print("\n📈 Top ML-ranked signals:")
    print(df.sort_values("ml_prob", ascending=False)[["instrument_key", "ml_prob"]].head(10))

    save_scores(conn, df)

    print("✅ ML scores saved to signal_scores.final_score")

    conn.close()


if __name__ == "__main__":
    main()
