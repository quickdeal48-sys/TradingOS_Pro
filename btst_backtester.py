#!/usr/bin/env python3

import argparse
import psycopg2
import pandas as pd
import numpy as np

DEFAULT_DSN = "dbname=trading user=postgres password=StrongPass123 host=127.0.0.1 port=5433"
DEFAULT_COST_PCT = 0.18

BLACKLIST = {
    "PAYTM", "SWIGGY", "ADANIGREEN", "ADANIENSOL",
    "DIXON", "BAJAJHLDNG", "TATATECH"
}


def get_conn(dsn):
    return psycopg2.connect(dsn)


def rsi(series, period=14):
    delta = series.diff()
    gain = delta.clip(lower=0)
    loss = -delta.clip(upper=0)
    avg_gain = gain.rolling(period).mean()
    avg_loss = loss.rolling(period).mean()
    rs = avg_gain / avg_loss.replace(0, np.nan)
    return (100 - (100 / (1 + rs))).fillna(50)


def load_stock_data(conn, start_date, end_date):
    q = """
    WITH universe AS (
        SELECT symbol FROM public.fno_universe
    ),
    daily AS (
        SELECT
            m.symbol,
            DATE(m.ts) AS trade_date,
            (ARRAY_AGG(m.open ORDER BY m.ts ASC))[1]::double precision AS day_open,
            MAX(m.high)::double precision AS day_high,
            MIN(m.low)::double precision AS day_low,
            (ARRAY_AGG(m.close ORDER BY m.ts DESC))[1]::double precision AS day_close,
            SUM(m.volume)::double precision AS day_volume
        FROM public.nse_equity_1m_clean m
        JOIN universe u ON m.symbol = u.symbol
        WHERE DATE(m.ts) BETWEEN %s AND %s
        GROUP BY m.symbol, DATE(m.ts)
    )
    SELECT *
    FROM daily
    ORDER BY symbol, trade_date;
    """
    df = pd.read_sql(q, conn, params=[start_date, end_date])
    df["trade_date"] = pd.to_datetime(df["trade_date"])
    return df


def load_index_data(conn, start_date, end_date):
    q = """
    SELECT index_name, trade_date, open, high, low, close
    FROM public.index_daily
    WHERE trade_date BETWEEN %s AND %s
      AND index_name IN ('NIFTY 50', 'INDIA VIX')
    ORDER BY index_name, trade_date;
    """
    idx = pd.read_sql(q, conn, params=[start_date, end_date])
    idx["trade_date"] = pd.to_datetime(idx["trade_date"])
    return idx


def prepare_stock_features(df):
    df = df.sort_values(["symbol", "trade_date"]).copy()
    g = df.groupby("symbol")

    df["stock_age"] = g.cumcount() + 1

    df["prev_close"] = g["day_close"].shift(1)
    df["ret_pct"] = (df["day_close"] / df["prev_close"] - 1) * 100

    df["vol_avg20"] = g["day_volume"].transform(lambda x: x.rolling(20).mean())
    df["volume_ratio"] = df["day_volume"] / df["vol_avg20"]

    df["high_20"] = g["day_high"].transform(lambda x: x.shift(1).rolling(20).max())

    df["ema9"] = g["day_close"].transform(lambda x: x.ewm(span=9, adjust=False).mean())
    df["ema20"] = g["day_close"].transform(lambda x: x.ewm(span=20, adjust=False).mean())

    df["rsi14"] = g["day_close"].transform(rsi)

    daily_range = df["day_high"] - df["day_low"]
    df["close_location"] = np.where(
        daily_range > 0,
        (df["day_close"] - df["day_low"]) / daily_range,
        0.5
    )

    df["tr1"] = df["day_high"] - df["day_low"]
    df["tr2"] = (df["day_high"] - df["prev_close"]).abs()
    df["tr3"] = (df["day_low"] - df["prev_close"]).abs()
    df["true_range"] = df[["tr1", "tr2", "tr3"]].max(axis=1)

    df["atr14"] = g["true_range"].transform(lambda x: x.rolling(14).mean())
    df["atr_pct"] = (df["atr14"] / df["day_close"]) * 100

    df["next_open"] = g["day_open"].shift(-1)
    df["overnight_gap_pct"] = ((df["next_open"] / df["day_close"]) - 1) * 100

    df["down_gap"] = df["overnight_gap_pct"].clip(upper=0)

    # STRICT historical downside gap risk; shifted to avoid lookahead.
    # Needs enough history; NaN will be rejected later.
    df["gap_risk_60"] = g["down_gap"].transform(
        lambda x: x.shift(1).rolling(60, min_periods=40).quantile(0.05)
    )

    return df


def build_market_regime(stock_df, index_df, vix_max=20.0, breadth_min=0.55):
    temp = stock_df.copy()
    temp["bullish"] = temp["day_close"] > temp["ema20"]

    breadth = (
        temp.groupby("trade_date")["bullish"]
        .mean()
        .reset_index()
        .rename(columns={"bullish": "breadth"})
    )

    nifty = index_df[index_df["index_name"] == "NIFTY 50"].copy()
    nifty = nifty.sort_values("trade_date")
    nifty["nifty_close"] = nifty["close"].astype(float)
    nifty["nifty_ema20"] = nifty["nifty_close"].ewm(span=20, adjust=False).mean()
    nifty["nifty_ema50"] = nifty["nifty_close"].ewm(span=50, adjust=False).mean()
    nifty["nifty_rsi14"] = rsi(nifty["nifty_close"], 14)
    nifty["nifty_ret_5"] = nifty["nifty_close"].pct_change(5) * 100

    nifty["nifty_regime_ok"] = (
        (nifty["nifty_close"] > nifty["nifty_ema20"]) &
        (nifty["nifty_ema20"] > nifty["nifty_ema50"]) &
        (nifty["nifty_rsi14"] >= 50) &
        (nifty["nifty_ret_5"] > -1.5)
    )

    nifty = nifty[
        ["trade_date", "nifty_close", "nifty_ema20", "nifty_ema50", "nifty_rsi14", "nifty_regime_ok"]
    ]

    vix = index_df[index_df["index_name"] == "INDIA VIX"].copy()
    vix = vix.sort_values("trade_date")
    vix["india_vix"] = vix["close"].astype(float)
    vix["vix_ema20"] = vix["india_vix"].ewm(span=20, adjust=False).mean()

    vix["vix_regime_ok"] = (
        (vix["india_vix"] <= vix_max) &
        (vix["india_vix"] <= vix["vix_ema20"] * 1.25)
    )

    vix = vix[["trade_date", "india_vix", "vix_ema20", "vix_regime_ok"]]

    regime = breadth.merge(nifty, on="trade_date", how="left")
    regime = regime.merge(vix, on="trade_date", how="left")

    regime["breadth_ok"] = regime["breadth"] >= breadth_min

    regime["market_regime_ok"] = (
        (regime["breadth_ok"] == True) &
        (regime["nifty_regime_ok"] == True) &
        (regime["vix_regime_ok"] == True)
    )

    return regime


def score(row):
    s = 0

    if row["day_close"] > row["high_20"]:
        s += 25

    if row["volume_ratio"] >= 2:
        s += 20
    elif row["volume_ratio"] >= 1.5:
        s += 10

    if row["rsi14"] >= 60:
        s += 15
    elif row["rsi14"] >= 55:
        s += 8

    if row["close_location"] >= 0.8:
        s += 20
    elif row["close_location"] >= 0.7:
        s += 10

    if row["ema9"] > row["ema20"]:
        s += 10

    if 0 < row["ret_pct"] <= 8:
        s += 10

    return s


def run_backtest(
    df,
    min_score,
    max_trades,
    cost_pct,
    max_atr_pct,
    max_gap_risk_abs,
    min_stock_age
):
    df["score"] = df.apply(score, axis=1)

    trades = df[
        (df["score"] >= min_score)
        & (df["day_close"] >= 50)
        & (df["volume_ratio"] >= 1.5)
        & (df["day_volume"] >= 100000)
        & (df["ret_pct"] <= 8)
        & (df["next_open"].notna())
        & (df["market_regime_ok"] == True)
        & (df["stock_age"] >= min_stock_age)
        & (df["atr_pct"].notna())
        & (df["atr_pct"] <= max_atr_pct)
        & (df["gap_risk_60"].notna())
        & (df["gap_risk_60"] >= -max_gap_risk_abs)
        & (~df["symbol"].isin(BLACKLIST))
    ].copy()

    trades["gross_pnl_pct"] = ((trades["next_open"] / trades["day_close"]) - 1) * 100
    trades = trades[trades["gross_pnl_pct"].between(-15, 15)].copy()

    trades["cost_pct"] = cost_pct
    trades["net_pnl_pct"] = trades["gross_pnl_pct"] - cost_pct

    trades = trades.sort_values(["trade_date", "score"], ascending=[True, False])
    trades = trades.groupby("trade_date").head(max_trades)

    return trades


def summarize(trades):
    if trades.empty:
        print("\nNo trades generated.")
        return

    gross_wins = trades[trades["gross_pnl_pct"] > 0]
    gross_losses = trades[trades["gross_pnl_pct"] <= 0]
    net_wins = trades[trades["net_pnl_pct"] > 0]
    net_losses = trades[trades["net_pnl_pct"] <= 0]

    gross_pf = gross_wins["gross_pnl_pct"].sum() / abs(gross_losses["gross_pnl_pct"].sum())
    net_pf = net_wins["net_pnl_pct"].sum() / abs(net_losses["net_pnl_pct"].sum())

    eq = trades["net_pnl_pct"].cumsum()
    dd = eq - eq.cummax()

    print("\n========= BTST V6.1 EVENT-HARDENED =========")
    print("Trades:", len(trades))
    print("Gross win rate:", round((trades["gross_pnl_pct"] > 0).mean() * 100, 2), "%")
    print("Net win rate:", round((trades["net_pnl_pct"] > 0).mean() * 100, 2), "%")
    print("Avg gross pnl:", round(trades["gross_pnl_pct"].mean(), 3), "%")
    print("Avg net pnl:", round(trades["net_pnl_pct"].mean(), 3), "%")
    print("Median net pnl:", round(trades["net_pnl_pct"].median(), 3), "%")
    print("Gross PF:", round(gross_pf, 3))
    print("Net PF:", round(net_pf, 3))
    print("Best net:", round(trades["net_pnl_pct"].max(), 3), "%")
    print("Worst net:", round(trades["net_pnl_pct"].min(), 3), "%")
    print("Max DD:", round(dd.min(), 3), "%")
    print("============================================")

    cols = [
        "symbol", "trade_date", "day_close", "next_open",
        "gross_pnl_pct", "net_pnl_pct", "stock_age",
        "atr_pct", "gap_risk_60", "breadth", "nifty_close", "india_vix"
    ]
    print("\nWorst trades:")
    print(trades.nsmallest(10, "net_pnl_pct")[cols].to_string(index=False))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start-date", required=True)
    ap.add_argument("--end-date", required=True)
    ap.add_argument("--min-score", type=int, default=70)
    ap.add_argument("--max-trades-per-day", type=int, default=5)
    ap.add_argument("--cost-pct", type=float, default=DEFAULT_COST_PCT)
    ap.add_argument("--vix-max", type=float, default=20.0)
    ap.add_argument("--breadth-min", type=float, default=0.55)
    ap.add_argument("--max-atr-pct", type=float, default=4.5)
    ap.add_argument("--max-gap-risk-abs", type=float, default=3.0)
    ap.add_argument("--min-stock-age", type=int, default=180)
    ap.add_argument("--dsn", default=DEFAULT_DSN)
    args = ap.parse_args()

    conn = get_conn(args.dsn)

    print("Loading F&O stock data...")
    stocks = load_stock_data(conn, args.start_date, args.end_date)
    print("Stock rows:", len(stocks))

    print("Preparing stock features...")
    stocks = prepare_stock_features(stocks)

    print("Loading NIFTY 50 + INDIA VIX...")
    idx = load_index_data(conn, args.start_date, args.end_date)
    print("Index rows:", len(idx))

    print("Building market regime...")
    regime = build_market_regime(
        stocks,
        idx,
        vix_max=args.vix_max,
        breadth_min=args.breadth_min
    )

    print("Regime days:", len(regime), "| OK days:", int(regime["market_regime_ok"].sum()))

    df = stocks.merge(regime, on="trade_date", how="left")
    df["market_regime_ok"] = df["market_regime_ok"].fillna(False)

    trades = run_backtest(
        df=df,
        min_score=args.min_score,
        max_trades=args.max_trades_per_day,
        cost_pct=args.cost_pct,
        max_atr_pct=args.max_atr_pct,
        max_gap_risk_abs=args.max_gap_risk_abs,
        min_stock_age=args.min_stock_age
    )

    trades.to_csv("btst_v6_1_event_hardened.csv", index=False)
    summarize(trades)

    print("\nSaved: btst_v6_1_event_hardened.csv")
    conn.close()


if __name__ == "__main__":
    main()
