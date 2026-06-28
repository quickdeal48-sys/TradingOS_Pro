import pandas as pd
from core.db import get_connection
from config.env import get_mode


def load_data(conn):
    mode = get_mode()

    if mode == "LIVE":
        source_table = "trading_os_pro.ohlc_1m"
    else:
        source_table = "trading_os_pro.ohlc_1m_replay"

    print(f"📡 Feature engine using: {source_table}")

    query = f"""
        SELECT instrument_key, ts, open, high, low, close, volume
        FROM {source_table}
        ORDER BY instrument_key, ts
    """

    return pd.read_sql(query, conn)


def compute_features(df):
    if df.empty:
        return df

    df = df.copy()

    df["price"] = df["close"]

    # Simple RSI approximation
    df["returns"] = df.groupby("instrument_key")["close"].pct_change()
    df["rsi"] = 50 + (df["returns"].fillna(0) * 100)

    # VWAP approximation
    df["vwap"] = df.groupby("instrument_key")["close"].transform("mean")

    # Volume average
    df["avg_volume"] = df.groupby("instrument_key")["volume"].transform("mean")

    return df[[
        "instrument_key",
        "ts",
        "price",
        "rsi",
        "vwap",
        "avg_volume"
    ]]


def insert_features(conn, df):
    if df.empty:
        print("⚠️ No feature data")
        return

    cur = conn.cursor()

    for _, row in df.iterrows():
        cur.execute("""
            INSERT INTO trading_os_pro.feature_intraday
            (instrument_key, ts, price, rsi, vwap, avg_volume)
            VALUES (%s,%s,%s,%s,%s,%s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET
                price = EXCLUDED.price,
                rsi = EXCLUDED.rsi,
                vwap = EXCLUDED.vwap,
                avg_volume = EXCLUDED.avg_volume
        """, (
            row["instrument_key"],
            row["ts"],
            float(row["price"]),
            float(row["rsi"]),
            float(row["vwap"]),
            float(row["avg_volume"])
        ))

    conn.commit()
    print(f"✅ Inserted/updated {len(df)} feature rows")


def main():
    print("📊 Running feature_intraday engine...")

    conn = get_connection()

    df = load_data(conn)
    df = compute_features(df)

    insert_features(conn, df)

    conn.close()


if __name__ == "__main__":
    main()
