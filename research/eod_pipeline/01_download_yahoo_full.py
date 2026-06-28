import time
import pandas as pd
import yfinance as yf
from sqlalchemy import create_engine, text
from datetime import datetime

DB_URL = "postgresql+psycopg2://postgres:StrongPass123@127.0.0.1:5433/trading"

START_DATE = "1990-01-01"
END_DATE = None
SLEEP_SECONDS = 0.25

YAHOO_SYMBOL_MAP = {
    "AEGISCHEM": "AEGISLOG.NS",
    "GET_D": "GVT&D.NS",
}

engine = create_engine(DB_URL)


def yahoo_symbol(symbol: str) -> str:
    if symbol in YAHOO_SYMBOL_MAP:
        return YAHOO_SYMBOL_MAP[symbol]
    if symbol.endswith(".NS"):
        return symbol
    return f"{symbol}.NS"


def prepare_tables():
    with engine.begin() as conn:
        conn.execute(text("""
            DROP TABLE IF EXISTS research.equity_adj_eod_v2_stage;
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS research.equity_adj_eod_v2
            (
                symbol text,
                trade_date date,
                open double precision,
                high double precision,
                low double precision,
                close double precision,
                adj_close double precision,
                volume bigint,
                adjustment_factor double precision,
                source text,
                yahoo_symbol text,
                download_timestamp timestamp,
                PRIMARY KEY(symbol, trade_date)
            );
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS research.yahoo_full_download_log
            (
                symbol text PRIMARY KEY,
                yahoo_symbol text,
                status text,
                rows_loaded integer,
                first_date date,
                last_date date,
                error text,
                started_at timestamp,
                finished_at timestamp
            );
        """))


def already_done(symbol: str) -> bool:
    with engine.begin() as conn:
        result = conn.execute(text("""
            SELECT status
            FROM research.yahoo_full_download_log
            WHERE symbol = :symbol
        """), {"symbol": symbol}).fetchone()

    return result is not None and result[0] == "SUCCESS"


def log_result(symbol, ysym, status, rows_loaded=0, first_date=None, last_date=None, error=None, started_at=None):
    with engine.begin() as conn:
        conn.execute(text("""
            INSERT INTO research.yahoo_full_download_log
            (
                symbol, yahoo_symbol, status, rows_loaded,
                first_date, last_date, error, started_at, finished_at
            )
            VALUES
            (
                :symbol, :yahoo_symbol, :status, :rows_loaded,
                :first_date, :last_date, :error, :started_at, now()
            )
            ON CONFLICT(symbol)
            DO UPDATE SET
                yahoo_symbol = EXCLUDED.yahoo_symbol,
                status = EXCLUDED.status,
                rows_loaded = EXCLUDED.rows_loaded,
                first_date = EXCLUDED.first_date,
                last_date = EXCLUDED.last_date,
                error = EXCLUDED.error,
                started_at = EXCLUDED.started_at,
                finished_at = now();
        """), {
            "symbol": symbol,
            "yahoo_symbol": ysym,
            "status": status,
            "rows_loaded": rows_loaded,
            "first_date": first_date,
            "last_date": last_date,
            "error": error,
            "started_at": started_at,
        })


def download_one(symbol: str):
    started_at = datetime.now()
    ysym = yahoo_symbol(symbol)

    try:
        print(f"Downloading {symbol} -> {ysym}")

        df = yf.download(
            ysym,
            start=START_DATE,
            end=END_DATE,
            auto_adjust=False,
            actions=False,
            progress=False,
            threads=False
        )

        # --------------------------------------------------
        # Retry using SME suffix if first attempt is empty
        # --------------------------------------------------

        if df.empty:

            print(f"{symbol}: .NS failed, trying -SM.NS ...")

            ysym_sme = f"{symbol}-SM.NS"

            df = yf.download(
                ysym_sme,
                start=START_DATE,
                end=END_DATE,
                auto_adjust=False,
                actions=False,
                progress=False,
                threads=False
            )

            if df.empty:

                log_result(
                    symbol,
                    ysym_sme,
                    "EMPTY",
                    0,
                    None,
                    None,
                    "empty dataframe after SME retry",
                    started_at
                )

                return

            print(f"{symbol}: SUCCESS using {ysym_sme}")

            # Important: store the actual Yahoo ticker that worked
            ysym = ysym_sme

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] for c in df.columns]

        df = df.reset_index()
        date_col = df.columns[0]

        out = pd.DataFrame({
            "symbol": symbol,
            "trade_date": pd.to_datetime(df[date_col]).dt.date,
            "open": df["Open"],
            "high": df["High"],
            "low": df["Low"],
            "close": df["Close"],
            "adj_close": df["Adj Close"],
            "volume": df["Volume"],
            "source": "YAHOO_FULL_V2",
            "yahoo_symbol": ysym,
            "download_timestamp": datetime.now()
        })

        out = out.dropna(subset=["trade_date", "close", "adj_close"])
        out = out[(out["close"] > 0) & (out["adj_close"] > 0)]

        out["adjustment_factor"] = out["adj_close"] / out["close"]

        if out.empty:
            log_result(symbol, ysym, "NO_VALID_ROWS", 0, None, None, "no valid positive rows", started_at)
            return

        out.to_sql(
            "equity_adj_eod_v2_stage",
            engine,
            schema="research",
            if_exists="replace",
            index=False
        )

        with engine.begin() as conn:
            conn.execute(text("""
                INSERT INTO research.equity_adj_eod_v2
                (
                    symbol, trade_date, open, high, low, close,
                    adj_close, volume, adjustment_factor,
                    source, yahoo_symbol, download_timestamp
                )
                SELECT
                    symbol, trade_date, open, high, low, close,
                    adj_close, volume, adjustment_factor,
                    source, yahoo_symbol, download_timestamp
                FROM research.equity_adj_eod_v2_stage
                ON CONFLICT(symbol, trade_date)
                DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    adj_close = EXCLUDED.adj_close,
                    volume = EXCLUDED.volume,
                    adjustment_factor = EXCLUDED.adjustment_factor,
                    source = EXCLUDED.source,
                    yahoo_symbol = EXCLUDED.yahoo_symbol,
                    download_timestamp = EXCLUDED.download_timestamp;
            """))

        log_result(
            symbol,
            ysym,
            "SUCCESS",
            len(out),
            out["trade_date"].min(),
            out["trade_date"].max(),
            None,
            started_at
        )

    except Exception as e:
        log_result(symbol, ysym, "FAILED", 0, None, None, str(e), started_at)
        print(f"FAILED {symbol}: {e}")


def main():
    prepare_tables()

    with engine.begin() as conn:
        symbols = pd.read_sql("""
            SELECT symbol
            FROM research.research_universe_20260624
            ORDER BY symbol
        """, conn)["symbol"].tolist()

    print(f"Symbols found: {len(symbols)}")

    for i, symbol in enumerate(symbols, 1):
        if already_done(symbol):
            print(f"[{i}/{len(symbols)}] SKIP {symbol}")
            continue

        print(f"[{i}/{len(symbols)}]")
        download_one(symbol)
        time.sleep(SLEEP_SECONDS)

    print("Yahoo full V2 download complete.")


if __name__ == "__main__":
    main()
