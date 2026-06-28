import pandas as pd
from core.db import get_connection
import numpy as np

BATCH_SIZE = 50000


# =========================
# FETCH RAW OHLC DATA
# =========================
def fetch_ohlc(conn, offset):
    return pd.read_sql(f"""
        SELECT instrument_key, ts, close, volume
        FROM trading_os_pro.ohlc_1m
        ORDER BY ts
        LIMIT {BATCH_SIZE} OFFSET {offset}
    """, conn)


# =========================
# COMPUTE FEATURES
# =========================
def compute_features(df):
    df = df.copy()

    # RSI (simple version)
    df["delta"] = df["close"].diff()

    gain = (df["delta"].clip(lower=0)).rolling(14).mean()
    loss = (-df["delta"].clip(upper=0)).rolling(14).mean()

    rs = gain / (loss + 1e-6)
    df["rsi"] = 100 - (100 / (1 + rs))

    # VWAP
    df["cum_vol"] = df.groupby("instrument_key")["volume"].cumsum()
    df["cum_vol_price"] = (df["close"] * df["volume"]).groupby(df["instrument_key"]).cumsum()

    df["vwap"] = df["cum_vol_price"] / (df["cum_vol"] + 1e-6)

    # Avg volume
    df["avg_volume"] = df.groupby("instrument_key")["volume"].transform(lambda x: x.rolling(20).mean())

    df = df.dropna()

    return df[["instrument_key", "ts", "close", "rsi", "vwap", "avg_volume", "volume"]]


# =========================
# SAVE FEATURES
# =========================
def save_features(conn, df):
    cur = conn.cursor()

    for _, row in df.iterrows():
        cur.execute("""
            INSERT INTO trading_os_pro.feature_intraday
            (instrument_key, ts, price, rsi, vwap, avg_volume, volume)
            VALUES (%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET
                price = EXCLUDED.price,
                rsi = EXCLUDED.rsi,
                vwap = EXCLUDED.vwap,
                avg_volume = EXCLUDED.avg_volume,
                volume = EXCLUDED.volume
        """, (
            row["instrument_key"],
            row["ts"],
            float(row["close"]),
            float(row["rsi"]),
            float(row["vwap"]),
            float(row["avg_volume"]),
            float(row["volume"])
        ))

    conn.commit()
    cur.close()


# =========================
# MAIN BACKFILL LOOP
# =========================
def main():
    print("🚀 Starting feature backfill...")

    conn = get_connection()

    offset = 0

    while True:
        df = fetch_ohlc(conn, offset)

        if df.empty:
            break

        print(f"📦 Processing batch offset: {offset} | Rows: {len(df)}")

        df_feat = compute_features(df)

        save_features(conn, df_feat)

        offset += BATCH_SIZE

    conn.close()

    print("✅ Backfill complete!")


if __name__ == "__main__":
    main()
