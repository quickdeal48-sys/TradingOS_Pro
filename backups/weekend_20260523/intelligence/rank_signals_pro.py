# -*- coding: utf-8 -*-
# =========================================================
# TradingOS_Pro — PRO Ranker
# Upstox-native institutional ranking
#
# Uses:
#   OHLCV  (full universe)
#   LTPC   (full universe)
#   Depth30 (optional bonus where available)
#
# Writes:
#   trading_os_pro.signal_scores
# =========================================================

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


def read_sql(conn, query):
    return pd.read_sql(query, conn)


def safe_num(series):
    return pd.to_numeric(series, errors="coerce").fillna(0.0)


# =========================================================
# FETCHERS
# =========================================================

def fetch_ohlc(conn):
    return read_sql(conn, f"""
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
    """)


def fetch_ltpc(conn):
    return read_sql(conn, f"""
        SELECT
            instrument_key,
            ltp,
            ltq,
            cp,
            atp,
            vtt,
            tbq,
            tsq,
            updated_at
        FROM {SCHEMA}.upstox_ltpc_state
        WHERE instrument_key LIKE 'NSE_EQ|%'
    """)


def fetch_depth(conn):
    bid_cols = ", ".join([f"bid_p{i}, bid_q{i}" for i in range(1, 31)])
    ask_cols = ", ".join([f"ask_p{i}, ask_q{i}" for i in range(1, 31)])

    return read_sql(conn, f"""
        SELECT
            instrument_key,
            ts,
            ltp,
            ltq,
            tbq,
            tsq,
            {bid_cols},
            {ask_cols}
        FROM {SCHEMA}.orderbook_depth_30
        WHERE instrument_key LIKE 'NSE_EQ|%'
    """)


# =========================================================
# OHLC SCORING
# =========================================================

def compute_ohlc_scores(df):
    if df.empty:
        return pd.DataFrame()

    df["ts"] = pd.to_datetime(df["ts"])

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = safe_num(df[col])

    df = df.sort_values(["instrument_key", "ts"])

    rows = []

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

        ret_total = ((c1 / c0) - 1.0) * 100.0

        if len(g) >= 6:
            c5 = float(g.iloc[-6]["close"])
            ret_5 = ((c1 / c5) - 1.0) * 100.0 if c5 > 0 else 0
        else:
            ret_5 = ret_total

        if len(g) >= 16:
            c15 = float(g.iloc[-16]["close"])
            ret_15 = ((c1 / c15) - 1.0) * 100.0 if c15 > 0 else ret_total
        else:
            ret_15 = ret_total

        avg_vol = g["volume"].replace(0, np.nan).mean()
        latest_vol = float(latest["volume"] or 0)

        vol_ratio = 0.0
        if avg_vol and not pd.isna(avg_vol) and avg_vol > 0:
            vol_ratio = min(latest_vol / avg_vol, 5.0)

        hi = float(g["high"].max())
        lo = float(g["low"].min())

        range_pct = ((hi - lo) / lo) * 100.0 if lo > 0 else 0.0

        score_momentum = (
            (0.50 * ret_5) +
            (0.35 * ret_15) +
            (0.15 * ret_total)
        )

        score_volume = vol_ratio * 20.0
        score_range = range_pct

        rows.append({
            "instrument_key": key,
            "ts": latest["ts"],
            "score_momentum": score_momentum,
            "score_volume": score_volume,
            "score_range": score_range,
        })

    return pd.DataFrame(rows)


# =========================================================
# LTPC SCORING
# =========================================================

def compute_ltpc_scores(df):
    if df.empty:
        return pd.DataFrame()

    for col in ["ltp", "ltq", "cp", "atp", "vtt", "tbq", "tsq"]:
        if col in df.columns:
            df[col] = safe_num(df[col])

    rows = []

    for _, r in df.iterrows():
        tbq = float(r.get("tbq", 0))
        tsq = float(r.get("tsq", 0))
        ltq = float(r.get("ltq", 0))
        ltp = float(r.get("ltp", 0))
        atp = float(r.get("atp", 0))

        pressure = 0.0
        if (tbq + tsq) > 0:
            pressure = ((tbq - tsq) / (tbq + tsq)) * 100.0

        activity = min(np.log1p(max(ltq, 0)), 10.0) * 5.0

        atp_bias = 0.0
        if atp > 0 and ltp > 0:
            atp_bias = ((ltp / atp) - 1.0) * 100.0

        rows.append({
            "instrument_key": r["instrument_key"],
            "score_ltpc_pressure": pressure + atp_bias,
            "score_trade_activity": activity,
        })

    return pd.DataFrame(rows)


# =========================================================
# DEPTH SCORING
# =========================================================

def compute_depth_scores(df):
    if df.empty:
        return pd.DataFrame()

    rows = []

    for _, r in df.iterrows():
        bid_q = [float(r.get(f"bid_q{i}", 0) or 0) for i in range(1, 31)]
        ask_q = [float(r.get(f"ask_q{i}", 0) or 0) for i in range(1, 31)]
        bid_p = [float(r.get(f"bid_p{i}", 0) or 0) for i in range(1, 31)]
        ask_p = [float(r.get(f"ask_p{i}", 0) or 0) for i in range(1, 31)]

        top_bid = sum(bid_q[:3])
        top_ask = sum(ask_q[:3])

        deep_bid = sum(bid_q[:10])
        deep_ask = sum(ask_q[:10])

        top_imb = 0.0
        if (top_bid + top_ask) > 0:
            top_imb = ((top_bid - top_ask) / (top_bid + top_ask)) * 100.0

        deep_imb = 0.0
        if (deep_bid + deep_ask) > 0:
            deep_imb = ((deep_bid - deep_ask) / (deep_bid + deep_ask)) * 100.0

        ltp = float(r.get("ltp", 0))
        best_bid = bid_p[0]
        best_ask = ask_p[0]

        spread_quality = 0.0
        if ltp > 0 and best_bid > 0 and best_ask > 0:
            spread_pct = ((best_ask - best_bid) / ltp) * 100.0
            spread_quality = max(0.0, 10.0 - spread_pct * 100.0)

        rows.append({
            "instrument_key": r["instrument_key"],
            "score_top_imbalance": top_imb,
            "score_deep_imbalance": deep_imb,
            "score_spread_quality": spread_quality,
        })

    return pd.DataFrame(rows)


# =========================================================
# FUSION
# =========================================================

def build_final_scores(ohlc, ltpc, depth):
    if ohlc.empty:
        return pd.DataFrame()

    base = ohlc.copy()

    if not ltpc.empty:
        base = base.merge(ltpc, on="instrument_key", how="left")

    if not depth.empty:
        base = base.merge(depth, on="instrument_key", how="left")

    cols = [
        "score_momentum",
        "score_volume",
        "score_range",
        "score_ltpc_pressure",
        "score_trade_activity",
        "score_top_imbalance",
        "score_deep_imbalance",
        "score_spread_quality",
    ]

    for c in cols:
        if c not in base.columns:
            base[c] = 0.0
        base[c] = safe_num(base[c])

    # PRODUCTION CALIBRATION
    base["score_top_imbalance"] = base["score_top_imbalance"].clip(-25, 25)
    base["score_deep_imbalance"] = base["score_deep_imbalance"].clip(-25, 25)
    base["score_ltpc_pressure"] = base["score_ltpc_pressure"].clip(-40, 40)
    base["score_trade_activity"] = base["score_trade_activity"].clip(0, 30)
    base["score_volume"] = base["score_volume"].clip(0, 40)
    base["score_range"] = base["score_range"].clip(0, 20)

    # DEPTH = BONUS ONLY
    base["final_score"] = (
        0.40 * base["score_momentum"] +
        0.18 * base["score_volume"] +
        0.10 * base["score_range"] +
        0.18 * base["score_ltpc_pressure"] +
        0.08 * base["score_trade_activity"] +
        0.04 * base["score_top_imbalance"] +
        0.015 * base["score_deep_imbalance"] +
        0.005 * base["score_spread_quality"]
    )

    base = base.sort_values("final_score", ascending=False).head(TOP_N).copy()
    base["rank"] = range(1, len(base) + 1)

    return base


# =========================================================
# DB WRITE
# =========================================================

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


def write_scores(conn, df):
    if df.empty:
        print("⚠️ No Pro scores generated")
        return

    cur = conn.cursor()

    for _, r in df.iterrows():
        cur.execute(f"""
            INSERT INTO {SCHEMA}.signal_scores
                (instrument_key, ts, final_score, rank)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (instrument_key, ts)
            DO UPDATE SET
                final_score = EXCLUDED.final_score,
                rank = EXCLUDED.rank
        """, (
            r["instrument_key"],
            r["ts"],
            float(r["final_score"]),
            int(r["rank"]),
        ))

    conn.commit()
    cur.close()

    print(f"✅ Pro-ranked top {len(df)} NSE_EQ instruments")


# =========================================================
# MAIN
# =========================================================

def main():
    print("🧠 Running PRO ranking engine...")

    conn = get_conn()

    try:
        setup_table(conn)

        ohlc = fetch_ohlc(conn)
        ltpc = fetch_ltpc(conn)
        depth = fetch_depth(conn)

        print(f"📊 OHLC rows : {len(ohlc)}")
        print(f"📡 LTPC rows : {len(ltpc)}")
        print(f"📘 D30 rows  : {len(depth)}")

        ohlc_scores = compute_ohlc_scores(ohlc)
        ltpc_scores = compute_ltpc_scores(ltpc)
        depth_scores = compute_depth_scores(depth)

        ranked = build_final_scores(ohlc_scores, ltpc_scores, depth_scores)

        write_scores(conn, ranked)

        print(ranked[["rank", "instrument_key", "final_score"]].head(20).to_string(index=False))

    finally:
        conn.close()


if __name__ == "__main__":
    main()
