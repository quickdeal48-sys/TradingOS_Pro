# -*- coding: utf-8 -*-
# =========================================================
# TradingOS_Pro — PRO Signal Builder
#
# Converts ranked intelligence into executable trade signals.
#
# Reads:
#   trading_os_pro.signal_scores
#   trading_os_pro.upstox_ltpc_state
#   trading_os_pro.orderbook_depth_30
#
# Writes:
#   trading_os_pro.trade_signals
#
# Output:
#   BUY / SELL / WATCH
#   entry, stop_loss, target, qty, confidence, reason
# =========================================================

import math
import psycopg2
import pandas as pd
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"
IST = ZoneInfo("Asia/Kolkata")

TOP_RANK_LIMIT = 30
MIN_FINAL_SCORE = 8.0
MIN_CONFIDENCE_TRADE = 65

CAPITAL = 1_000_000
RISK_PER_TRADE_PCT = 0.005
MAX_QTY_PER_TRADE = 5000

STOP_LOSS_PCT = 0.0075
TARGET_RR = 2.0

MAX_SPREAD_PCT = 0.30
MIN_LTP = 5


def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def read_sql(conn, query):
    return pd.read_sql(query, conn)


def setup_table(conn):
    cur = conn.cursor()

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.trade_signals (
            id BIGSERIAL PRIMARY KEY,
            instrument_key TEXT NOT NULL,
            ts TIMESTAMP NOT NULL,
            signal TEXT NOT NULL,
            entry NUMERIC,
            stop_loss NUMERIC,
            target NUMERIC,
            qty INTEGER,
            confidence NUMERIC,
            rank INTEGER,
            final_score NUMERIC,
            reason TEXT,
            created_at TIMESTAMP DEFAULT NOW()
        );
    """)

    cur.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_trade_signals_ts
        ON {SCHEMA}.trade_signals (ts DESC);
    """)

    cur.execute(f"""
        CREATE INDEX IF NOT EXISTS idx_trade_signals_key_ts
        ON {SCHEMA}.trade_signals (instrument_key, ts DESC);
    """)

    conn.commit()
    cur.close()


def fetch_ranked(conn):
    return read_sql(conn, f"""
        SELECT instrument_key, ts, final_score, rank
        FROM {SCHEMA}.signal_scores
        WHERE instrument_key LIKE 'NSE_EQ|%'
          AND ts = (
              SELECT MAX(ts)
              FROM {SCHEMA}.signal_scores
              WHERE instrument_key LIKE 'NSE_EQ|%'
          )
        ORDER BY rank ASC
        LIMIT {TOP_RANK_LIMIT}
    """)


def fetch_ltpc(conn):
    return read_sql(conn, f"""
        SELECT instrument_key, ltp, ltq, cp, atp, vtt, tbq, tsq, updated_at
        FROM {SCHEMA}.upstox_ltpc_state
        WHERE instrument_key LIKE 'NSE_EQ|%'
    """)


def fetch_depth(conn):
    bid_cols = ", ".join([f"bid_p{i}, bid_q{i}" for i in range(1, 31)])
    ask_cols = ", ".join([f"ask_p{i}, ask_q{i}" for i in range(1, 31)])

    return read_sql(conn, f"""
        SELECT instrument_key, ts, ltp, ltq, tbq, tsq,
               {bid_cols},
               {ask_cols}
        FROM {SCHEMA}.orderbook_depth_30
        WHERE instrument_key LIKE 'NSE_EQ|%'
    """)


def safe_float(x, default=0.0):
    try:
        if x is None or pd.isna(x):
            return default
        return float(x)
    except Exception:
        return default


def safe_int(x, default=0):
    try:
        if x is None or pd.isna(x):
            return default
        return int(float(x))
    except Exception:
        return default


def calc_depth_metrics(row):
    if row is None or row.empty:
        return {
            "has_depth": False,
            "top_imbalance": 0.0,
            "deep_imbalance": 0.0,
            "spread_pct": 999.0,
            "best_bid": 0.0,
            "best_ask": 0.0,
        }

    r = row.iloc[0]

    bid_q = [safe_float(r.get(f"bid_q{i}", 0)) for i in range(1, 31)]
    ask_q = [safe_float(r.get(f"ask_q{i}", 0)) for i in range(1, 31)]
    bid_p = [safe_float(r.get(f"bid_p{i}", 0)) for i in range(1, 31)]
    ask_p = [safe_float(r.get(f"ask_p{i}", 0)) for i in range(1, 31)]

    best_bid = bid_p[0]
    best_ask = ask_p[0]
    ltp = safe_float(r.get("ltp", 0))

    top_bid = sum(bid_q[:3])
    top_ask = sum(ask_q[:3])
    deep_bid = sum(bid_q[:10])
    deep_ask = sum(ask_q[:10])

    top_imbalance = 0.0
    if top_bid + top_ask > 0:
        top_imbalance = ((top_bid - top_ask) / (top_bid + top_ask)) * 100.0

    deep_imbalance = 0.0
    if deep_bid + deep_ask > 0:
        deep_imbalance = ((deep_bid - deep_ask) / (deep_bid + deep_ask)) * 100.0

    spread_pct = 999.0
    if best_bid > 0 and best_ask > 0 and ltp > 0:
        spread_pct = ((best_ask - best_bid) / ltp) * 100.0

    return {
        "has_depth": True,
        "top_imbalance": top_imbalance,
        "deep_imbalance": deep_imbalance,
        "spread_pct": spread_pct,
        "best_bid": best_bid,
        "best_ask": best_ask,
    }


def calc_confidence(rank, final_score, ltpc_pressure, trade_activity, depth):
    rank_score = max(0, 100 - (rank - 1) * 2.5)
    score_component = min(max(final_score * 5, 0), 100)

    pressure_component = min(max((ltpc_pressure + 50), 0), 100)
    activity_component = min(max(trade_activity, 0), 100)

    depth_component = 50.0
    if depth["has_depth"]:
        depth_component = 50 + (0.30 * depth["top_imbalance"]) + (0.20 * depth["deep_imbalance"])
        depth_component = min(max(depth_component, 0), 100)

    confidence = (
        0.30 * rank_score +
        0.30 * score_component +
        0.20 * pressure_component +
        0.10 * activity_component +
        0.10 * depth_component
    )

    return round(float(min(max(confidence, 0), 100)), 2)


def build_signal(row, ltpc_row, depth_row):
    key = row["instrument_key"]
    rank = safe_int(row["rank"])
    final_score = safe_float(row["final_score"])

    if ltpc_row is None or ltpc_row.empty:
        return {
            "instrument_key": key,
            "signal": "WATCH",
            "entry": None,
            "stop_loss": None,
            "target": None,
            "qty": 0,
            "confidence": 0,
            "rank": rank,
            "final_score": final_score,
            "reason": "No LTPC state available",
        }

    l = ltpc_row.iloc[0]

    ltp = safe_float(l.get("ltp", 0))
    ltq = safe_float(l.get("ltq", 0))
    atp = safe_float(l.get("atp", 0))
    tbq = safe_float(l.get("tbq", 0))
    tsq = safe_float(l.get("tsq", 0))

    if ltp < MIN_LTP:
        return {
            "instrument_key": key,
            "signal": "WATCH",
            "entry": ltp,
            "stop_loss": None,
            "target": None,
            "qty": 0,
            "confidence": 0,
            "rank": rank,
            "final_score": final_score,
            "reason": "LTP below minimum filter",
        }

    ltpc_pressure = 0.0
    if tbq + tsq > 0:
        ltpc_pressure = ((tbq - tsq) / (tbq + tsq)) * 100.0

    trade_activity = min(math.log1p(max(ltq, 0)) * 10.0, 100.0)

    depth = calc_depth_metrics(depth_row)

    confidence = calc_confidence(
        rank=rank,
        final_score=final_score,
        ltpc_pressure=ltpc_pressure,
        trade_activity=trade_activity,
        depth=depth,
    )

    bullish = 0
    bearish = 0
    reasons = []

    if rank <= TOP_RANK_LIMIT:
        bullish += 1
        reasons.append(f"rank<={TOP_RANK_LIMIT}")

    if final_score >= MIN_FINAL_SCORE:
        bullish += 1
        reasons.append("score_ok")

    if atp > 0 and ltp > atp:
        bullish += 1
        reasons.append("ltp_above_atp")

    if tbq > tsq:
        bullish += 1
        reasons.append("tbq_gt_tsq")

    if ltpc_pressure > 10:
        bullish += 1
        reasons.append("positive_ltpc_pressure")

    if depth["has_depth"]:
        if depth["spread_pct"] <= MAX_SPREAD_PCT:
            bullish += 1
            reasons.append("spread_ok")
        else:
            reasons.append("spread_wide")

        if depth["top_imbalance"] > 10:
            bullish += 1
            reasons.append("top_bid_imbalance")

        if depth["deep_imbalance"] > 5:
            bullish += 1
            reasons.append("deep_bid_imbalance")

    if atp > 0 and ltp < atp:
        bearish += 1

    if tsq > tbq:
        bearish += 1

    if ltpc_pressure < -10:
        bearish += 1

    if depth["has_depth"] and depth["top_imbalance"] < -10:
        bearish += 1

    signal = "WATCH"

    if confidence >= MIN_CONFIDENCE_TRADE and bullish >= 4 and bearish <= 1:
        signal = "BUY"

    elif confidence >= MIN_CONFIDENCE_TRADE and bearish >= 3 and bullish <= 2:
        signal = "SELL"

    entry = round(ltp, 2)

    if signal == "BUY":
        stop_loss = round(entry * (1 - STOP_LOSS_PCT), 2)
        risk_per_share = max(entry - stop_loss, 0.01)
        target = round(entry + (risk_per_share * TARGET_RR), 2)

    elif signal == "SELL":
        stop_loss = round(entry * (1 + STOP_LOSS_PCT), 2)
        risk_per_share = max(stop_loss - entry, 0.01)
        target = round(entry - (risk_per_share * TARGET_RR), 2)

    else:
        stop_loss = None
        target = None
        risk_per_share = None

    qty = 0
    if signal in ["BUY", "SELL"] and risk_per_share:
        risk_amount = CAPITAL * RISK_PER_TRADE_PCT
        qty = int(risk_amount / risk_per_share)
        qty = max(1, min(qty, MAX_QTY_PER_TRADE))

    reason = (
        f"bullish={bullish}; bearish={bearish}; "
        f"ltpc_pressure={ltpc_pressure:.2f}; "
        f"top_imb={depth['top_imbalance']:.2f}; "
        f"deep_imb={depth['deep_imbalance']:.2f}; "
        f"spread={depth['spread_pct']:.3f}; "
        f"tags={','.join(reasons)}"
    )

    return {
        "instrument_key": key,
        "signal": signal,
        "entry": entry,
        "stop_loss": stop_loss,
        "target": target,
        "qty": qty,
        "confidence": confidence,
        "rank": rank,
        "final_score": final_score,
        "reason": reason,
    }


def write_signals(conn, signals):
    cur = conn.cursor()
    ts = datetime.now(IST).replace(tzinfo=None)

    for s in signals:
        cur.execute(f"""
            INSERT INTO {SCHEMA}.trade_signals (
                instrument_key,
                ts,
                signal,
                entry,
                stop_loss,
                target,
                qty,
                confidence,
                rank,
                final_score,
                reason
            )
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        """, (
            s["instrument_key"],
            ts,
            s["signal"],
            s["entry"],
            s["stop_loss"],
            s["target"],
            s["qty"],
            s["confidence"],
            s["rank"],
            s["final_score"],
            s["reason"],
        ))

    conn.commit()
    cur.close()

    print(f"✅ Wrote {len(signals)} trade signals")


def main():
    print("🧠 Running PRO Signal Builder...")

    conn = get_conn()

    try:
        setup_table(conn)

        ranked = fetch_ranked(conn)
        ltpc = fetch_ltpc(conn)
        depth = fetch_depth(conn)

        print(f"📊 Ranked rows : {len(ranked)}")
        print(f"📡 LTPC rows   : {len(ltpc)}")
        print(f"📘 D30 rows    : {len(depth)}")

        if ranked.empty:
            print("⚠️ No ranked rows found")
            return

        signals = []

        for _, r in ranked.iterrows():
            key = r["instrument_key"]

            ltpc_row = ltpc[ltpc["instrument_key"] == key]
            depth_row = depth[depth["instrument_key"] == key]

            s = build_signal(r, ltpc_row, depth_row)
            signals.append(s)

        write_signals(conn, signals)

        out = pd.DataFrame(signals)
        print(
            out[
                [
                    "rank",
                    "instrument_key",
                    "signal",
                    "entry",
                    "stop_loss",
                    "target",
                    "qty",
                    "confidence",
                ]
            ].head(30).to_string(index=False)
        )

    finally:
        conn.close()


if __name__ == "__main__":
    main()
