import pandas as pd
import numpy as np
from core.db import get_connection

SYMBOL = "JIOFIN"


def load_data(conn):
    query = """
    SELECT
        o.symbol,
        m.instrument_key,
        o.ts,
        o.close,
        o.volume
    FROM public.ohlc_intraday o
    JOIN research.instrument_symbol_map m
      ON o.symbol = m.symbol
    WHERE o.symbol = %s
      AND o.ts >= CURRENT_DATE - INTERVAL '90 days'
    ORDER BY o.ts
    """

    return pd.read_sql(query, conn, params=(SYMBOL,))


def compute_features(df):

    df = df.copy()

    # RSI
    delta = df["close"].diff()

    gain = delta.clip(lower=0).rolling(14).mean()
    loss = (-delta.clip(upper=0)).rolling(14).mean()

    rs = gain / (loss + 1e-6)

    df["rsi"] = 100 - (100 / (1 + rs))

    # VWAP
    df["cum_vol"] = df["volume"].cumsum()
    df["cum_vol_price"] = (df["close"] * df["volume"]).cumsum()

    df["vwap"] = (
        df["cum_vol_price"] /
        (df["cum_vol"] + 1e-6)
    )

    df["avg_volume"] = (
        df["volume"]
        .rolling(20)
        .mean()
    )

    df["price_vs_vwap"] = (
        df["close"] /
        (df["vwap"] + 1e-6)
    )

    df["volume_strength"] = (
        df["volume"] /
        (df["avg_volume"] + 1e-6)
    )

    return df


def generate_signals(df):

    df = df.copy()

    long_condition = (
        (df["price_vs_vwap"] > 1.002)
        &
        (df["volume_strength"] > 2.0)
    )

    short_condition = (
        (df["price_vs_vwap"] < 0.998)
        &
        (df["volume_strength"] > 2.0)
    )

    df["long_signal"] = (
        long_condition
        &
        (~long_condition.shift(1).fillna(False))
    )

    df["short_signal"] = (
        short_condition
        &
        (~short_condition.shift(1).fillna(False))
    )

    print()
    print("Long transitions:", df["long_signal"].sum())
    print("Short transitions:", df["short_signal"].sum())
    print("Total transitions:",
      df["long_signal"].sum() + df["short_signal"].sum())
    print()

    signals = []

    for i in range(len(df) - 30):

        row = df.iloc[i]

        direction = None

        if row["long_signal"]:
            direction = "LONG"

        elif row["short_signal"]:
            direction = "SHORT"

        if direction is None:
            continue

        entry_price = row["close"]
        exit_row = df.iloc[i + 30]
        exit_price = exit_row["close"]

        if direction == "LONG":
            ret = (exit_price - entry_price) / entry_price
        else:
            ret = (entry_price - exit_price) / entry_price

        signals.append({
            "symbol": row["symbol"],
            "instrument_key": row["instrument_key"],
            "signal_ts": row["ts"],
            "direction": direction,
            "entry_price": entry_price,
            "exit_ts": exit_row["ts"],
            "exit_price": exit_price,
            "forward_return": ret,
            "win_loss": int(ret > 0)
        })

    return pd.DataFrame(signals)


def main():

    print("Loading data...")

    conn = get_connection()

    df = load_data(conn)

    print("Rows:", len(df))

    df = compute_features(df)

    signals = generate_signals(df)

    print("Signals:", len(signals))
    print()
    print("Win Rate:")
    print(signals["win_loss"].mean())

    print()
    print("Forward Return Summary:")
    print(signals["forward_return"].describe())

    print(signals.head())

    conn.close()


if __name__ == "__main__":
    main()
