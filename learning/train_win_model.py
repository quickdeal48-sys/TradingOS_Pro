import pandas as pd
from core.db import get_connection
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report
import joblib

MODEL_PATH = "learning/win_model.pkl"


# =========================
# LOAD DATA (FIXED WITH LATERAL JOIN)
# =========================
def load_data(conn):
    return pd.read_sql("""
        SELECT 
            t.instrument_key,
            t.entry_ts,
            t.side,
            t.pnl,

            f.price,
            f.rsi,
            f.vwap,
            f.volume,
            f.avg_volume

        FROM trading_os_pro.trade_outcomes t

        JOIN trading_os_pro.feature_intraday f
        ON t.instrument_key = f.instrument_key
        AND date_trunc('minute', t.entry_ts) = f.ts

        WHERE t.entry_ts >= '2020-01-01'
    """, conn)
# =========================
# FEATURE ENGINEERING
# =========================
def build_features(df):
    df = df.copy()

    # Target
    df["target"] = (df["pnl"] > 0).astype(int)

    # Direction
    df["is_long"] = (df["side"] == "LONG").astype(int)

    # 🔥 REAL FEATURES
    df["price_vs_vwap"] = df["price"] / (df["vwap"] + 1e-6)
    df["volume_strength"] = df["volume"] / (df["avg_volume"] + 1e-6)

    # Clean data
    df = df.dropna()

    X = df[["is_long", "rsi", "price_vs_vwap", "volume_strength"]]
    y = df["target"]

    return X, y


# =========================
# TRAIN MODEL
# =========================
def main():
    print("🧠 Training ML with properly aligned features...")

    conn = get_connection()
    df = load_data(conn)
    conn.close()

    print(f"📊 Rows loaded: {len(df)}")

    X, y = build_features(df)

    print(f"📊 Rows after feature engineering: {len(X)}")

    # Time-based split (NO leakage)
    split = int(len(X) * 0.8)

    X_train = X.iloc[:split]
    X_test = X.iloc[split:]

    y_train = y.iloc[:split]
    y_test = y.iloc[split:]

    # Model
    model = RandomForestClassifier(
        n_estimators=150,
        max_depth=7,
        random_state=42,
        n_jobs=-1
    )

    model.fit(X_train, y_train)

    preds = model.predict(X_test)

    print("\n📈 Model Evaluation:")
    print(classification_report(y_test, preds))

    # Save model
    joblib.dump(model, MODEL_PATH)

    print(f"\n✅ Model saved: {MODEL_PATH}")


if __name__ == "__main__":
    main()
