import time
import pandas as pd
import yfinance as yf
from sqlalchemy import create_engine, text

DB_URL = "postgresql+psycopg2://postgres:StrongPass123@127.0.0.1:5433/trading"

START_DATE = "2026-05-09"
END_DATE = "2026-06-25"   # yfinance end date is exclusive

YAHOO_SYMBOL_MAP = {
    "AEGISCHEM": "AEGISLOG.NS",
    "GET_D": "GVT&D.NS",
}

engine = create_engine(DB_URL)

def yahoo_symbol(sym):
    return YAHOO_SYMBOL_MAP.get(sym, f"{sym}.NS")

with engine.begin() as conn:
    symbols = pd.read_sql("""
        SELECT symbol
        FROM research.research_universe_20260624
        ORDER BY symbol
    """, conn)["symbol"].tolist()

print(f"Symbols to update: {len(symbols)}")

success = 0
failed = []

for i, sym in enumerate(symbols, 1):
    ysym = yahoo_symbol(sym)

    try:
        print(f"[{i}/{len(symbols)}] {sym} -> {ysym}")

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

        if isinstance(df.columns, pd.MultiIndex):
            df.columns = [c[0] for c in df.columns]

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
            "source": "YAHOO_DAILY"
        })

        out = out.dropna(subset=["adj_close"])
        out = out[out["adj_close"] > 0]

        if out.empty:
            failed.append((sym, "no_valid_rows"))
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
                INSERT INTO research.equity_adj_eod
                (
                    symbol, trade_date, open, high, low, close,
                    adj_close, volume, source, source_file
                )
                SELECT
                    symbol, trade_date, open, high, low, close,
                    adj_close, volume, 'YAHOO_DAILY',
                    'update_yahoo_recent_eod.py'
                FROM research.equity_adj_eod_yahoo_stage
                ON CONFLICT (symbol, trade_date)
                DO UPDATE SET
                    open = EXCLUDED.open,
                    high = EXCLUDED.high,
                    low = EXCLUDED.low,
                    close = EXCLUDED.close,
                    adj_close = EXCLUDED.adj_close,
                    volume = EXCLUDED.volume,
                    source = EXCLUDED.source,
                    source_file = EXCLUDED.source_file;
            """))

        success += 1
        time.sleep(0.20)

    except Exception as e:
        failed.append((sym, str(e)))
        print(f"FAILED {sym}: {e}")

print(f"Success: {success}")
print(f"Failed: {len(failed)}")

if failed:
    pd.DataFrame(failed, columns=["symbol", "reason"]).to_csv(
        "yahoo_recent_eod_failed.csv",
        index=False
    )
    print("Saved yahoo_recent_eod_failed.csv")
