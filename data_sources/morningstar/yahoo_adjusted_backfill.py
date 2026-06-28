import time
import pandas as pd
import yfinance as yf
from sqlalchemy import create_engine, text

DB_URL = "postgresql+psycopg2://postgres:StrongPass123@127.0.0.1:5433/trading"

START_DATE = "2024-01-01"
END_DATE = "2026-05-27"

engine = create_engine(DB_URL)

def yahoo_symbol(nse_symbol: str) -> str:
    return f"{nse_symbol}.NS"

with engine.begin() as conn:
    conn.execute(text("""
        CREATE TABLE IF NOT EXISTS research.equity_adj_eod_yahoo (
            symbol text NOT NULL,
            trade_date date NOT NULL,
            open double precision,
            high double precision,
            low double precision,
            close double precision,
            adj_close double precision,
            volume bigint,
            source text DEFAULT 'YAHOO',
            created_at timestamp DEFAULT now(),
            PRIMARY KEY (symbol, trade_date)
        );
    """))

    symbols = pd.read_sql("""
        SELECT symbol
        FROM research.adj_missing_symbols
        WHERE symbol IN (
            SELECT DISTINCT symbol
            FROM research.equity_eod_clean
            WHERE trade_date >= '2024-01-01'
        )
        ORDER BY symbol;
    """, conn)["symbol"].tolist()

print(f"Symbols to backfill: {len(symbols)}")

success = 0
failed = []

for i, sym in enumerate(symbols, 1):

    ysym = yahoo_symbol(sym)

    try:

        print(f"[{i}/{len(symbols)}] Downloading {ysym}")

        df = yf.download(
            ysym,
            start=START_DATE,
            end=END_DATE,
            auto_adjust=False,
            progress=False,
            threads=False
        )

        if df.empty:
            failed.append((sym, "empty"))
            continue

        # Flatten MultiIndex returned by newer yfinance

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] for c in df.columns]

        print(df.columns)

        df = df.reset_index()

        date_col = df.columns[0]

        out = pd.DataFrame({
            "symbol": sym,
            "trade_date": pd.to_datetime(df[date_col]).dt.date,
            "open": df["Open"],
            "high": df["High"],
            "low": df["Low"],
            "close": df["Close"],
            "adj_close": df["Adj Close"],
            "volume": df["Volume"],
            "source": "YAHOO"
        })

        out = out.dropna(subset=["adj_close"])

        if out.empty:
            failed.append((sym, "no_rows_after_cleanup"))
            continue

        out.to_sql(
            "equity_adj_eod_yahoo_stage",
            engine,
            schema="research",
            if_exists="replace",
            index=False
        )

        with engine.begin() as conn:

            conn.execute(text("""
                INSERT INTO research.equity_adj_eod_yahoo
                (
                    symbol,
                    trade_date,
                    open,
                    high,
                    low,
                    close,
                    adj_close,
                    volume,
                    source
                )
                SELECT
                    symbol,
                    trade_date,
                    open,
                    high,
                    low,
                    close,
                    adj_close,
                    volume,
                    source
                FROM research.equity_adj_eod_yahoo_stage
                ON CONFLICT (symbol, trade_date)
                DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    adj_close = EXCLUDED.adj_close,
                    volume = EXCLUDED.volume,
                    source = EXCLUDED.source;
            """))

        success += 1

        time.sleep(0.25)

    except Exception as e:

        failed.append((sym, str(e)))

        print("FAILED:", sym, e)

print("Success:", success)
print("Failed:", len(failed))

if failed:
    pd.DataFrame(failed, columns=["symbol", "reason"]).to_csv(
        "yahoo_backfill_failed.csv",
        index=False
    )
    print("Saved yahoo_backfill_failed.csv")
