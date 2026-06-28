import pandas as pd
from core.db import get_connection

PROCESS_NAME = "feature_intraday_v2"
LOOKBACK_BARS = 30
MAX_ROWS = 250000


def get_checkpoint(conn):
    cur = conn.cursor()
    cur.execute("""
        SELECT last_ts
        FROM trading_os_pro.feature_checkpoint
        WHERE process_name = %s
    """, (PROCESS_NAME,))
    row = cur.fetchone()
    cur.close()

    if row and row[0]:
        return row[0]

    return pd.Timestamp("2026-06-14 00:00:00")


def update_checkpoint(conn, last_ts):
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO trading_os_pro.feature_checkpoint
        (process_name, last_ts)
        VALUES (%s, %s)
        ON CONFLICT (process_name)
        DO UPDATE SET last_ts = EXCLUDED.last_ts
    """, (PROCESS_NAME, last_ts))
    conn.commit()
    cur.close()


def load_data(conn, last_ts):
    query = """
        WITH target_symbols AS (
            SELECT DISTINCT symbol, instrument_key
            FROM research.instrument_symbol_map
        ),
        new_bars AS (
            SELECT
                m.instrument_key,
                o.symbol,
                o.ts,
                o.close,
                o.volume
            FROM public.ohlc_intraday o
            JOIN target_symbols m
              ON o.symbol = m.symbol
            WHERE o.interval = '1m'
              AND o.ts > %s
            ORDER BY o.ts ASC
            LIMIT %s
        ),
        symbols_touched AS (
            SELECT DISTINCT symbol
            FROM new_bars
        ),
        lookback AS (
            SELECT
                m.instrument_key,
                o.symbol,
                o.ts,
                o.close,
                o.volume
            FROM public.ohlc_intraday o
            JOIN target_symbols m
              ON o.symbol = m.symbol
            JOIN symbols_touched st
              ON o.symbol = st.symbol
            WHERE o.interval = '1m'
              AND o.ts <= %s
              AND o.ts >= %s::timestamp - INTERVAL '3 days'
        )
        SELECT *
        FROM (
            SELECT * FROM lookback
            UNION ALL
            SELECT * FROM new_bars
        ) x
        ORDER BY symbol, ts;
    """

    return pd.read_sql(
        query,
        conn,
        params=(last_ts, MAX_ROWS, last_ts, last_ts)
    )


def compute_features(df, last_ts):
    if df.empty:
        return df

    df = df.copy()
    df["ts"] = pd.to_datetime(df["ts"])
    df["close"] = pd.to_numeric(df["close"], errors="coerce")
    df["volume"] = pd.to_numeric(df["volume"], errors="coerce").fillna(0)

    df = df.dropna(subset=["close"])
    df = df.sort_values(["symbol", "ts"])

    df["price"] = df["close"]

    df["delta"] = df.groupby("symbol")["close"].diff()

    gain = df["delta"].clip(lower=0)
    loss = -df["delta"].clip(upper=0)

    avg_gain = gain.groupby(df["symbol"]).transform(
        lambda x: x.rolling(14, min_periods=14).mean()
    )
    avg_loss = loss.groupby(df["symbol"]).transform(
        lambda x: x.rolling(14, min_periods=14).mean()
    )

    rs = avg_gain / (avg_loss + 1e-9)
    df["rsi"] = 100 - (100 / (1 + rs))

    df["cum_vol"] = df.groupby("symbol")["volume"].cumsum()
    df["cum_vol_price"] = (df["close"] * df["volume"]).groupby(df["symbol"]).cumsum()
    df["vwap"] = df["cum_vol_price"] / (df["cum_vol"] + 1e-9)

    df["avg_volume"] = df.groupby("symbol")["volume"].transform(
        lambda x: x.rolling(20, min_periods=20).mean()
    )

    out = df[df["ts"] > pd.to_datetime(last_ts)].copy()

    out = out.dropna(subset=["rsi", "vwap", "avg_volume"])

    return out[[
        "instrument_key",
        "symbol",
        "ts",
        "price",
        "rsi",
        "vwap",
        "avg_volume",
        "volume"
    ]]


def save_features(conn, df):
    if df.empty:
        print("⚠️ No computed features to save")
        return 0

    cur = conn.cursor()

    rows = [
        (
            r.instrument_key,
            r.symbol,
            r.ts,
            float(r.price),
            float(r.rsi),
            float(r.vwap),
            float(r.avg_volume),
            float(r.volume),
        )
        for r in df.itertuples(index=False)
    ]

    cur.executemany("""
        INSERT INTO trading_os_pro.feature_intraday
        (instrument_key, symbol, ts, price, rsi, vwap, avg_volume, volume)
        VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        ON CONFLICT (instrument_key, ts)
        DO UPDATE SET
            symbol = EXCLUDED.symbol,
            price = EXCLUDED.price,
            rsi = EXCLUDED.rsi,
            vwap = EXCLUDED.vwap,
            avg_volume = EXCLUDED.avg_volume,
            volume = EXCLUDED.volume
    """, rows)

    conn.commit()
    cur.close()

    return len(rows)


def main():
    print("📊 Running feature_intraday_v2...")

    conn = get_connection()

    last_ts = get_checkpoint(conn)
    print(f"🔖 Last checkpoint: {last_ts}")

    df = load_data(conn, last_ts)
    print(f"📥 Loaded rows including lookback: {len(df)}")

    if df.empty:
        print("✅ No new data")
        conn.close()
        return

    features = compute_features(df, last_ts)
    print(f"🧮 Computed feature rows: {len(features)}")

    saved = save_features(conn, features)
    print(f"✅ Saved feature rows: {saved}")

    if not features.empty:
        new_checkpoint = features["ts"].max()
        update_checkpoint(conn, new_checkpoint)
        print(f"🔖 Updated checkpoint: {new_checkpoint}")

    conn.close()


if __name__ == "__main__":
    main()
