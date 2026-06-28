# =========================================================
# ORDERFLOW ENGINE — TradingOS_Pro FINAL FIXED VERSION
# Reads : trading_os_pro.ohlc_1m
# Writes: trading_os_pro.orderflow_1m
# Writes: trading_os_pro.orderflow_signals
# =========================================================

import time
import math
import psycopg2
import pandas as pd
import numpy as np
from datetime import datetime
from zoneinfo import ZoneInfo
from psycopg2.extras import execute_values


# =========================
# CONFIG
# =========================

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SCHEMA = "trading_os_pro"

LOOKBACK_CANDLES = 80
ENGINE_SLEEP_SECONDS = 10

VOL_LOOKBACK = 20
DELTA_LOOKBACK = 20
MIN_SIGNAL_SCORE = 60

IST = ZoneInfo("Asia/Kolkata")


# =========================
# SAFE TYPE CONVERSION
# =========================

def to_python(val):
    if val is None:
        return None

    try:
        if pd.isna(val):
            return None
    except Exception:
        pass

    if isinstance(val, (np.integer,)):
        return int(val)

    if isinstance(val, (np.floating,)):
        return float(val)

    if isinstance(val, (np.bool_,)):
        return bool(val)

    return val


# =========================
# DB
# =========================

def get_conn():
    return psycopg2.connect(**DB_CONFIG)


def setup_db(conn):
    cur = conn.cursor()

    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.orderflow_1m (
            instrument_key TEXT NOT NULL,
            ts TIMESTAMP NOT NULL,

            open NUMERIC,
            high NUMERIC,
            low NUMERIC,
            close NUMERIC,
            volume NUMERIC,

            buy_volume NUMERIC,
            sell_volume NUMERIC,
            delta NUMERIC,
            cumulative_delta NUMERIC,

            volume_avg NUMERIC,
            volume_ratio NUMERIC,

            imbalance_ratio NUMERIC,
            price_change_pct NUMERIC,
            candle_range_pct NUMERIC,
            body_pct NUMERIC,

            absorption_score NUMERIC,
            exhaustion_score NUMERIC,
            imbalance_score NUMERIC,
            breakout_score NUMERIC,

            orderflow_score NUMERIC,
            orderflow_label TEXT,

            created_at TIMESTAMP DEFAULT NOW(),

            PRIMARY KEY (instrument_key, ts)
        );
    """)

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.orderflow_signals (
            id BIGSERIAL PRIMARY KEY,
            instrument_key TEXT NOT NULL,
            ts TIMESTAMP NOT NULL,
            signal_type TEXT,
            orderflow_score NUMERIC,
            delta NUMERIC,
            imbalance_ratio NUMERIC,
            volume_ratio NUMERIC,
            close NUMERIC,
            reason TEXT,
            created_at TIMESTAMP DEFAULT NOW(),

            UNIQUE (instrument_key, ts, signal_type)
        );
    """)

    conn.commit()
    cur.close()

    print("✅ Orderflow tables ready")


# =========================
# DATA FETCH
# =========================

def fetch_recent_instruments(conn):
    cur = conn.cursor()

    cur.execute(f"""
        SELECT DISTINCT instrument_key
        FROM {SCHEMA}.ohlc_1m
        WHERE ts >= NOW() - INTERVAL '1 day'
        ORDER BY instrument_key;
    """)

    rows = cur.fetchall()
    cur.close()

    return [r[0] for r in rows]


def fetch_candles(conn, instrument_key):
    query = f"""
        SELECT instrument_key, ts, open, high, low, close, volume
        FROM {SCHEMA}.ohlc_1m
        WHERE instrument_key = %s
        ORDER BY ts DESC
        LIMIT %s;
    """

    df = pd.read_sql(query, conn, params=(instrument_key, LOOKBACK_CANDLES))

    if df.empty:
        return df

    return df.sort_values("ts").reset_index(drop=True)


# =========================
# ORDERFLOW CALCULATION
# =========================

def calculate_orderflow(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()

    for col in ["open", "high", "low", "close", "volume"]:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    df = df.dropna(subset=["open", "high", "low", "close"])
    df["volume"] = df["volume"].fillna(0).astype(float)

    if len(df) < 25:
        return pd.DataFrame()

    df["prev_close"] = df["close"].shift(1)

    df["price_change_pct"] = (
        (df["close"] - df["prev_close"])
        / df["prev_close"].replace(0, np.nan)
        * 100
    ).fillna(0.0)

    df["candle_range_pct"] = (
        (df["high"] - df["low"])
        / df["open"].replace(0, np.nan)
        * 100
    ).fillna(0.0)

    df["body_pct"] = (
        (df["close"] - df["open"]).abs()
        / df["open"].replace(0, np.nan)
        * 100
    ).fillna(0.0)

    # ✅ Critical fix: use float columns from the beginning
    df["buy_volume"] = 0.0
    df["sell_volume"] = 0.0

    mask_up = df["close"] > df["prev_close"]
    mask_down = df["close"] < df["prev_close"]
    mask_equal = df["close"] == df["prev_close"]

    df.loc[mask_up, "buy_volume"] = df.loc[mask_up, "volume"]
    df.loc[mask_down, "sell_volume"] = df.loc[mask_down, "volume"]

    df.loc[mask_equal, "buy_volume"] = df.loc[mask_equal, "volume"] * 0.5
    df.loc[mask_equal, "sell_volume"] = df.loc[mask_equal, "volume"] * 0.5

    # First row fallback
    first_idx = df.index[0]
    if pd.isna(df.loc[first_idx, "prev_close"]):
        df.loc[first_idx, "buy_volume"] = df.loc[first_idx, "volume"] * 0.5
        df.loc[first_idx, "sell_volume"] = df.loc[first_idx, "volume"] * 0.5

    df["delta"] = df["buy_volume"] - df["sell_volume"]
    df["cumulative_delta"] = df["delta"].cumsum()

    df["volume_avg"] = df["volume"].rolling(VOL_LOOKBACK).mean()
    df["volume_ratio"] = (
        df["volume"] / df["volume_avg"].replace(0, np.nan)
    ).fillna(0.0)

    df["imbalance_ratio"] = (
        df["delta"] / df["volume"].replace(0, np.nan)
    ).fillna(0.0)

    df["delta_avg_abs"] = df["delta"].abs().rolling(DELTA_LOOKBACK).mean()
    df["delta_strength"] = (
        df["delta"].abs() / df["delta_avg_abs"].replace(0, np.nan)
    ).fillna(0.0)

    # =========================
    # SCORES
    # =========================

    df["imbalance_score"] = 0.0
    df.loc[df["imbalance_ratio"].abs() >= 0.40, "imbalance_score"] += 25.0
    df.loc[df["imbalance_ratio"].abs() >= 0.65, "imbalance_score"] += 25.0
    df.loc[df["volume_ratio"] >= 1.5, "imbalance_score"] += 20.0

    # Absorption:
    # High volume + strong delta + small body/range
    df["absorption_score"] = 0.0
    df.loc[
        (df["volume_ratio"] >= 1.8)
        & (df["delta_strength"] >= 1.5)
        & (df["body_pct"] <= 0.20),
        "absorption_score",
    ] += 45.0

    df.loc[
        (df["volume_ratio"] >= 2.5)
        & (df["candle_range_pct"] <= 0.35),
        "absorption_score",
    ] += 25.0

    # Exhaustion:
    # price moving but delta weakening
    df["delta_prev"] = df["delta"].shift(1)
    df["exhaustion_score"] = 0.0

    df.loc[
        (df["price_change_pct"] > 0)
        & (df["delta"] < df["delta_prev"])
        & (df["volume_ratio"] >= 1.5),
        "exhaustion_score",
    ] += 35.0

    df.loc[
        (df["price_change_pct"] < 0)
        & (df["delta"] > df["delta_prev"])
        & (df["volume_ratio"] >= 1.5),
        "exhaustion_score",
    ] += 35.0

    # Breakout confirmation
    df["prev_20_high"] = df["high"].rolling(20).max().shift(1)
    df["prev_20_low"] = df["low"].rolling(20).min().shift(1)

    df["breakout_score"] = 0.0

    df.loc[
        (df["close"] > df["prev_20_high"])
        & (df["delta"] > 0)
        & (df["volume_ratio"] >= 1.5),
        "breakout_score",
    ] += 60.0

    df.loc[
        (df["close"] < df["prev_20_low"])
        & (df["delta"] < 0)
        & (df["volume_ratio"] >= 1.5),
        "breakout_score",
    ] += 60.0

    df["orderflow_score"] = (
        df["imbalance_score"]
        + df["absorption_score"]
        + df["breakout_score"]
        - df["exhaustion_score"]
    )

    df["orderflow_label"] = "NO_SIGNAL"

    df.loc[
        (df["breakout_score"] >= 60)
        & (df["delta"] > 0),
        "orderflow_label",
    ] = "BULLISH_BREAKOUT_DELTA"

    df.loc[
        (df["breakout_score"] >= 60)
        & (df["delta"] < 0),
        "orderflow_label",
    ] = "BEARISH_BREAKDOWN_DELTA"

    df.loc[
        (df["absorption_score"] >= 45)
        & (df["delta"] > 0),
        "orderflow_label",
    ] = "BUY_ABSORPTION"

    df.loc[
        (df["absorption_score"] >= 45)
        & (df["delta"] < 0),
        "orderflow_label",
    ] = "SELL_ABSORPTION"

    df.loc[
        (df["exhaustion_score"] >= 35)
        & (df["price_change_pct"] > 0),
        "orderflow_label",
    ] = "BUY_EXHAUSTION"

    df.loc[
        (df["exhaustion_score"] >= 35)
        & (df["price_change_pct"] < 0),
        "orderflow_label",
    ] = "SELL_EXHAUSTION"

    return df


# =========================
# BATCH DB WRITES
# =========================

def batch_upsert_orderflow(conn, rows):
    if not rows:
        return

    values = []

    for r in rows:
        values.append(tuple(to_python(x) for x in [
            r["instrument_key"],
            r["ts"],
            r["open"],
            r["high"],
            r["low"],
            r["close"],
            r["volume"],
            r["buy_volume"],
            r["sell_volume"],
            r["delta"],
            r["cumulative_delta"],
            r["volume_avg"],
            r["volume_ratio"],
            r["imbalance_ratio"],
            r["price_change_pct"],
            r["candle_range_pct"],
            r["body_pct"],
            r["absorption_score"],
            r["exhaustion_score"],
            r["imbalance_score"],
            r["breakout_score"],
            r["orderflow_score"],
            r["orderflow_label"],
        ]))

    cur = conn.cursor()

    execute_values(cur, f"""
        INSERT INTO {SCHEMA}.orderflow_1m (
            instrument_key,
            ts,
            open,
            high,
            low,
            close,
            volume,
            buy_volume,
            sell_volume,
            delta,
            cumulative_delta,
            volume_avg,
            volume_ratio,
            imbalance_ratio,
            price_change_pct,
            candle_range_pct,
            body_pct,
            absorption_score,
            exhaustion_score,
            imbalance_score,
            breakout_score,
            orderflow_score,
            orderflow_label
        ) VALUES %s
        ON CONFLICT (instrument_key, ts)
        DO UPDATE SET
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            volume = EXCLUDED.volume,
            buy_volume = EXCLUDED.buy_volume,
            sell_volume = EXCLUDED.sell_volume,
            delta = EXCLUDED.delta,
            cumulative_delta = EXCLUDED.cumulative_delta,
            volume_avg = EXCLUDED.volume_avg,
            volume_ratio = EXCLUDED.volume_ratio,
            imbalance_ratio = EXCLUDED.imbalance_ratio,
            price_change_pct = EXCLUDED.price_change_pct,
            candle_range_pct = EXCLUDED.candle_range_pct,
            body_pct = EXCLUDED.body_pct,
            absorption_score = EXCLUDED.absorption_score,
            exhaustion_score = EXCLUDED.exhaustion_score,
            imbalance_score = EXCLUDED.imbalance_score,
            breakout_score = EXCLUDED.breakout_score,
            orderflow_score = EXCLUDED.orderflow_score,
            orderflow_label = EXCLUDED.orderflow_label;
    """, values)

    conn.commit()
    cur.close()


def batch_insert_signals(conn, rows):
    values = []

    for r in rows:
        score = float(to_python(r["orderflow_score"]) or 0.0)
        label = str(to_python(r["orderflow_label"]) or "NO_SIGNAL")

        if score < MIN_SIGNAL_SCORE:
            continue

        if label == "NO_SIGNAL":
            continue

        reason = (
            f"label={label}, "
            f"score={score:.1f}, "
            f"delta={float(to_python(r['delta']) or 0):.0f}, "
            f"imbalance={float(to_python(r['imbalance_ratio']) or 0):.2f}, "
            f"vol_ratio={float(to_python(r['volume_ratio']) or 0):.2f}, "
            f"close={float(to_python(r['close']) or 0):.2f}"
        )

        values.append(tuple(to_python(x) for x in [
            r["instrument_key"],
            r["ts"],
            label,
            score,
            r["delta"],
            r["imbalance_ratio"],
            r["volume_ratio"],
            r["close"],
            reason,
        ]))

    if not values:
        return

    cur = conn.cursor()

    execute_values(cur, f"""
        INSERT INTO {SCHEMA}.orderflow_signals (
            instrument_key,
            ts,
            signal_type,
            orderflow_score,
            delta,
            imbalance_ratio,
            volume_ratio,
            close,
            reason
        ) VALUES %s
        ON CONFLICT (instrument_key, ts, signal_type)
        DO NOTHING;
    """, values)

    conn.commit()
    cur.close()


# =========================
# ENGINE
# =========================

def process_one(conn, instrument_key):
    df = fetch_candles(conn, instrument_key)

    if df.empty or len(df) < 25:
        return None

    odf = calculate_orderflow(df)

    if odf.empty:
        return None

    return odf.iloc[-1].copy()


def run_engine():
    conn = get_conn()
    setup_db(conn)

    print("🚀 Orderflow engine started")

    while True:
        try:
            started = datetime.now(IST)

            instruments = fetch_recent_instruments(conn)

            print(
                f"\n🔁 Orderflow cycle {started.strftime('%H:%M:%S')} | "
                f"instruments={len(instruments)}"
            )

            rows = []
            signal_count = 0

            for instrument_key in instruments:
                latest = process_one(conn, instrument_key)

                if latest is None:
                    continue

                rows.append(latest)

                score = float(to_python(latest["orderflow_score"]) or 0.0)
                label = str(to_python(latest["orderflow_label"]) or "NO_SIGNAL")

                if score >= MIN_SIGNAL_SCORE and label != "NO_SIGNAL":
                    signal_count += 1
                    print(
                        f"🔥 OF {latest['instrument_key']} "
                        f"{label} "
                        f"score={score:.1f} "
                        f"delta={float(to_python(latest['delta']) or 0):.0f} "
                        f"imb={float(to_python(latest['imbalance_ratio']) or 0):.2f} "
                        f"volR={float(to_python(latest['volume_ratio']) or 0):.2f}"
                    )

            batch_upsert_orderflow(conn, rows)
            batch_insert_signals(conn, rows)

            ended = datetime.now(IST)

            print(
                f"✅ Orderflow done | rows={len(rows)} | "
                f"signals={signal_count} | "
                f"time={(ended - started).total_seconds():.1f}s"
            )

            time.sleep(ENGINE_SLEEP_SECONDS)

        except KeyboardInterrupt:
            print("\n🛑 Orderflow engine stopped manually")
            break

        except Exception as e:
            conn.rollback()
            print("❌ Orderflow engine error:", e)
            time.sleep(ENGINE_SLEEP_SECONDS)

    conn.close()


if __name__ == "__main__":
    run_engine()
