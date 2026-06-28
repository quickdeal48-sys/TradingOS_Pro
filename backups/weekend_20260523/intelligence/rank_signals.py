# -*- coding: utf-8 -*-

import psycopg2
import pandas as pd
import numpy as np

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
TOP_N = 300
LOOKBACK_MINUTES = 45


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def fetch_ohlc(conn):
    query = f"""
        SELECT
            instrument_key,
            ts,
            open,
            high,
            low,
            close,
            volume
        FROM {SCHEMA}.ohlc_1m
        WHERE instrument_key LIKE 'NSE_EQ|%'
          AND ts >= NOW() - INTERVAL '{LOOKBACK_MINUTES} minutes'
        ORDER BY instrument_key, ts
    """
    return pd.read_sql(query, conn)


def score_symbols(df):
    if df.empty:
        return pd.DataFrame()

    df["ts"] = pd.to_datetime(df["ts"])

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["instrument_key", "close"])
    df = df.sort_values(["instrument_key", "ts"])

    ranked = []

    for key, g in df.groupby("instrument_key"):
        g = g.tail(30).copy()

        if len(g) < 10:
            continue

        latest = g.iloc[-1]
        first = g.iloc[0]

        c0 = float(first["close"])
        c1 = float(latest["close"])

        if c0 <= 0:
            continue

        ret = ((c1 / c0) - 1.0) * 100.0

        avg_vol = g["volume"].replace(0, np.nan).mean()
        latest_vol = float(latest["volume"] or 0)

        vol_score = 0
        if avg_vol and not pd.isna(avg_vol):
            vol_score = min(latest_vol / avg_vol, 5.0)

        high_range = float(g["high"].max())
        low_range = float(g["low"].min())

        range_score = 0
        if low_range > 0:
            range_score = ((high_range - low_range) / low_range) * 100.0

        final_score = (
            (ret * 0.5)
            + (vol_score * 20.0)
            + (range_score * 0.3)
        )

        ranked.append({
            "instrument_key": key,
            "ts": latest["ts"],
            "final_score": final_score,
        })

    out = pd.DataFrame(ranked)

    if out.empty:
        return out

    out = out.sort_values("final_score", ascending=False).head(TOP_N).copy()
    out["rank"] = range(1, len(out) + 1)

    return out


def setup_table(conn):
    cur = conn.cursor()

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.signal_scores (
            instrument_key TEXT NOT NULL,
            ts TIMESTAMP NOT NULL,
            final_score NUMERIC,
            rank INTEGER,
            PRIMARY KEY (instrument_key, ts)
        )
    """)

    conn.commit()
    cur.close()


def write_scores(conn, scores):
    if scores.empty:
        print("⚠️ No scores generated")
        return

    cur = conn.cursor()

    cur.execute(f"""
        DELETE FROM {SCHEMA}.signal_scores
        WHERE ts > NOW() + INTERVAL '1 day'
    """)

    for _, row in scores.iterrows():
        cur.execute(f"""
            INSERT INTO {SCHEMA}.signal_scores
                (instrument_key, ts, final_score, rank)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET
                final_score = EXCLUDED.final_score,
                rank = EXCLUDED.rank
        """, (
            row["instrument_key"],
            row["ts"],
            float(row["final_score"]),
            int(row["rank"]),
        ))

    conn.commit()
    cur.close()

    print(f"✅ Ranked top {len(scores)} Upstox NSE_EQ instruments")


def main():
    print("🧠 Running Upstox-native ranking engine...")

    conn = get_conn()

    try:
        setup_table(conn)

        df = fetch_ohlc(conn)
        print(f"📊 OHLC rows loaded: {len(df)}")

        ranked = score_symbols(df)
        write_scores(conn, ranked)

    finally:
        conn.close()


if __name__ == "__main__":
    main()
