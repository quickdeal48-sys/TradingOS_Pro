import numpy as np
import pandas as pd
from sqlalchemy import create_engine, text


DB_DSN = "postgresql+psycopg2://postgres:StrongPass123@127.0.0.1:5433/trading"


# =========================
# BASIC OPERATORS
# =========================

def cs_rank(df: pd.DataFrame) -> pd.DataFrame:
    return df.rank(axis=1, pct=True)


def ts_rank(s: pd.Series, window: int) -> pd.Series:
    return s.rolling(window).apply(
        lambda x: pd.Series(x).rank(pct=True).iloc[-1],
        raw=False
    )


def delta(s: pd.Series, d: int) -> pd.Series:
    return s - s.shift(d)


def delay(s: pd.Series, d: int) -> pd.Series:
    return s.shift(d)


def correlation(x: pd.Series, y: pd.Series, d: int) -> pd.Series:
    return x.rolling(d).corr(y)


def covariance(x: pd.Series, y: pd.Series, d: int) -> pd.Series:
    return x.rolling(d).cov(y)


def scale_df(df: pd.DataFrame) -> pd.DataFrame:
    return df.div(df.abs().sum(axis=1), axis=0)


def signed_power(x, a):
    return np.sign(x) * (np.abs(x) ** a)


# =========================
# LOAD DAILY BARS FROM 1M
# =========================

def load_daily_bars(engine, start_date: str, end_date: str) -> pd.DataFrame:
query = text("""
    SELECT
        instrument_key AS symbol,
        DATE(ts) AS ts,
        FIRST_VALUE(open) OVER w AS open,
        MAX(high) OVER w AS high,
        MIN(low) OVER w AS low,
        LAST_VALUE(close) OVER w AS close,
        SUM(volume) OVER w AS volume,
        AVG(close) OVER w AS vwap
    FROM trading_os_pro.ohlc_1m
    WHERE ts::date BETWEEN :start_date AND :end_date
    WINDOW w AS (
        PARTITION BY instrument_key, DATE(ts)
        ORDER BY ts
        ROWS BETWEEN UNBOUNDED PRECEDING AND UNBOUNDED FOLLOWING
    )
""")
    df = pd.read_sql(query, engine, params={
        "start_date": start_date,
        "end_date": end_date
    })

    df = df.drop_duplicates(["symbol", "ts"])
    df["ts"] = pd.to_datetime(df["ts"])
    df = df.sort_values(["symbol", "ts"])

    return df


# =========================
# PIVOT
# =========================

def pivot_data(df):
    fields = {}

    for col in ["open", "high", "low", "close", "volume", "vwap"]:
        fields[col] = df.pivot(index="ts", columns="symbol", values=col).sort_index()

    fields["returns"] = fields["close"].pct_change()
    fields["adv20"] = fields["volume"].rolling(20).mean()

    return fields


# =========================
# ALPHA CALCULATION
# =========================

def calculate_20_alphas(f):
    open_ = f["open"]
    high = f["high"]
    low = f["low"]
    close = f["close"]
    volume = f["volume"]
    vwap = f["vwap"]
    returns = f["returns"]
    adv20 = f["adv20"]

    alphas = {}

    # Alpha #2
    alphas["alpha_002"] = -cs_rank(
        np.log(volume).diff(2)
    ).rolling(6).corr(
        cs_rank((close - open_) / open_)
    )

    # Alpha #5
    alphas["alpha_005"] = (
        cs_rank(open_ - vwap.rolling(10).mean())
        * (-cs_rank((close - vwap).abs()))
    )

    # Alpha #7
    a7 = -volume.copy()
    cond = adv20 < volume
    a7 = (
        -close.diff(7).abs().apply(lambda s: ts_rank(s, 60))
        * np.sign(close.diff(7))
    )
    alphas["alpha_007"] = a7.where(cond, -1)

    # Alpha #9
    dc1 = close.diff(1)
    alphas["alpha_009"] = dc1.where(
        dc1.rolling(5).min() > 0,
        dc1.where(dc1.rolling(5).max() < 0, -dc1)
    )

    # Alpha #12
    alphas["alpha_012"] = np.sign(volume.diff(1)) * (-close.diff(1))

    # Alpha #21
    ma8 = close.rolling(8).mean()
    std8 = close.rolling(8).std()
    ma2 = close.rolling(2).mean()
    alphas["alpha_021"] = np.where(
        (ma8 + std8) < ma2,
        -1,
        np.where(
            ma2 < (ma8 - std8),
            1,
            np.where(volume / adv20 >= 1, 1, -1)
        )
    )
    alphas["alpha_021"] = pd.DataFrame(alphas["alpha_021"], index=close.index, columns=close.columns)

    # Alpha #25
    alphas["alpha_025"] = cs_rank((-returns * adv20 * vwap * (high - close)))

    # Alpha #28
    corr_adv_low = adv20.rolling(5).corr(low)
    alphas["alpha_028"] = scale_df((corr_adv_low + ((high + low) / 2)) - close)

    # Alpha #31 simplified
    alphas["alpha_031"] = (
        cs_rank(cs_rank(cs_rank(-cs_rank(cs_rank(close.diff(10))))))
        + cs_rank(-close.diff(3))
        + np.sign(scale_df(adv20.rolling(12).corr(low)))
    )

    # Alpha #34
    alphas["alpha_034"] = cs_rank(
        (1 - cs_rank(returns.rolling(2).std() / returns.rolling(5).std()))
        + (1 - cs_rank(close.diff(1)))
    )

    # Alpha #38
    alphas["alpha_038"] = -cs_rank(close.apply(lambda s: ts_rank(s, 10))) * cs_rank(close / open_)

    # Alpha #41
    alphas["alpha_041"] = np.sqrt(high * low) - vwap

    # Alpha #42
    alphas["alpha_042"] = cs_rank(vwap - close) / cs_rank(vwap + close)

    # Alpha #43
    alphas["alpha_043"] = (
        (volume / adv20).apply(lambda s: ts_rank(s, 20))
        * (-close.diff(7)).apply(lambda s: ts_rank(s, 8))
    )

    # Alpha #46
    slope = ((delay(close, 20) - delay(close, 10)) / 10) - ((delay(close, 10) - close) / 10)
    alphas["alpha_046"] = np.where(
        slope > 0.25,
        -1,
        np.where(slope < 0, 1, -1 * close.diff(1))
    )
    alphas["alpha_046"] = pd.DataFrame(alphas["alpha_046"], index=close.index, columns=close.columns)

    # Alpha #49
    alphas["alpha_049"] = np.where(
        slope < -0.1,
        1,
        -1 * close.diff(1)
    )
    alphas["alpha_049"] = pd.DataFrame(alphas["alpha_049"], index=close.index, columns=close.columns)

    # Alpha #51
    alphas["alpha_051"] = np.where(
        slope < -0.05,
        1,
        -1 * close.diff(1)
    )
    alphas["alpha_051"] = pd.DataFrame(alphas["alpha_051"], index=close.index, columns=close.columns)

    # Alpha #52
    low5 = low.rolling(5).min()
    alphas["alpha_052"] = (
        ((-low5) + delay(low5, 5))
        * cs_rank((returns.rolling(240).sum() - returns.rolling(20).sum()) / 220)
        * volume.apply(lambda s: ts_rank(s, 5))
    )

    # Alpha #53
    candle_pos = ((close - low) - (high - close)) / ((close - low).replace(0, np.nan))
    alphas["alpha_053"] = -candle_pos.diff(9)

    # Alpha #101
    alphas["alpha_101"] = (close - open_) / ((high - low) + 0.001)

    # Mega alpha: normalized average
    alpha_frames = []
    for name, a in alphas.items():
        a = pd.DataFrame(a, index=close.index, columns=close.columns)
        alpha_frames.append(cs_rank(a))

    mega = sum(alpha_frames) / len(alpha_frames)
    alphas["mega_alpha"] = mega

    return alphas


# =========================
# FLATTEN
# =========================

def flatten_alphas(alphas):
    frames = []

    for name, df in alphas.items():
        tmp = df.stack().reset_index()
        tmp.columns = ["ts", "symbol", name]
        frames.append(tmp)

    out = frames[0]

    for f in frames[1:]:
        out = out.merge(f, on=["ts", "symbol"], how="outer")

    out["ts"] = pd.to_datetime(out["ts"]).dt.date
    return out


# =========================
# SAVE TO DB
# =========================

def save_to_db(engine, df):
    rows = df.to_dict("records")

    insert_sql = text("""
        INSERT INTO trading_os_pro.alpha_signals_daily (
            ts, symbol,
            alpha_002, alpha_005, alpha_007, alpha_009, alpha_012,
            alpha_021, alpha_025, alpha_028, alpha_031, alpha_034,
            alpha_038, alpha_041, alpha_042, alpha_043, alpha_046,
            alpha_049, alpha_051, alpha_052, alpha_053, alpha_101,
            mega_alpha
        )
        VALUES (
            :ts, :symbol,
            :alpha_002, :alpha_005, :alpha_007, :alpha_009, :alpha_012,
            :alpha_021, :alpha_025, :alpha_028, :alpha_031, :alpha_034,
            :alpha_038, :alpha_041, :alpha_042, :alpha_043, :alpha_046,
            :alpha_049, :alpha_051, :alpha_052, :alpha_053, :alpha_101,
            :mega_alpha
        )
        ON CONFLICT (ts, symbol)
        DO UPDATE SET
            alpha_002 = EXCLUDED.alpha_002,
            alpha_005 = EXCLUDED.alpha_005,
            alpha_007 = EXCLUDED.alpha_007,
            alpha_009 = EXCLUDED.alpha_009,
            alpha_012 = EXCLUDED.alpha_012,
            alpha_021 = EXCLUDED.alpha_021,
            alpha_025 = EXCLUDED.alpha_025,
            alpha_028 = EXCLUDED.alpha_028,
            alpha_031 = EXCLUDED.alpha_031,
            alpha_034 = EXCLUDED.alpha_034,
            alpha_038 = EXCLUDED.alpha_038,
            alpha_041 = EXCLUDED.alpha_041,
            alpha_042 = EXCLUDED.alpha_042,
            alpha_043 = EXCLUDED.alpha_043,
            alpha_046 = EXCLUDED.alpha_046,
            alpha_049 = EXCLUDED.alpha_049,
            alpha_051 = EXCLUDED.alpha_051,
            alpha_052 = EXCLUDED.alpha_052,
            alpha_053 = EXCLUDED.alpha_053,
            alpha_101 = EXCLUDED.alpha_101,
            mega_alpha = EXCLUDED.mega_alpha,
            created_at = now();
    """)

    with engine.begin() as conn:
        conn.execute(insert_sql, rows)


# =========================
# MAIN
# =========================

def main():
    engine = create_engine(DB_DSN)

    start_date = "2024-01-01"
    end_date = "2026-05-14"

    print("Loading daily bars...")
    daily = load_daily_bars(engine, start_date, end_date)

    print("Pivoting data...")
    fields = pivot_data(daily)

    print("Calculating 20 alphas...")
    alphas = calculate_20_alphas(fields)

    print("Flattening...")
    output = flatten_alphas(alphas)

    output = output.replace([np.inf, -np.inf], np.nan)
    output = output.dropna(subset=["mega_alpha"])

    print("Saving to DB...")
    save_to_db(engine, output)

    print("Done.")
    print(output.tail())


if __name__ == "__main__":
    main()
