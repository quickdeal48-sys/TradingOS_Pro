import os
import glob
import io
from datetime import datetime
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

ROOT = "/mnt/e/Trading/Samco_Extracted/csv"
BATCH_SIZE = 10000

DB = {
    "host": "/var/run/postgresql",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
}


def conn():
    return psycopg2.connect(**DB)


def setup():
    sql = """
    CREATE TABLE IF NOT EXISTS archive.ingestion_checkpoint (
        source_file text PRIMARY KEY,
        market text,
        status text,
        rows_loaded bigint DEFAULT 0,
        error text,
        updated_at timestamp DEFAULT now()
    );
    """
    with conn() as c:
        with c.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS archive;")
            cur.execute(sql)
        c.commit()


def already_done(path):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute(
                "SELECT status FROM archive.ingestion_checkpoint WHERE source_file=%s",
                (path,),
            )
            r = cur.fetchone()
            return r and r[0] == "DONE"


def checkpoint(path, market, status, rows=0, error=None):
    with conn() as c:
        with c.cursor() as cur:
            cur.execute(
                """
                INSERT INTO archive.ingestion_checkpoint
                (source_file, market, status, rows_loaded, error, updated_at)
                VALUES (%s,%s,%s,%s,%s,now())
                ON CONFLICT (source_file)
                DO UPDATE SET
                    market=EXCLUDED.market,
                    status=EXCLUDED.status,
                    rows_loaded=EXCLUDED.rows_loaded,
                    error=EXCLUDED.error,
                    updated_at=now()
                """,
                (path, market, status, rows, error),
            )
        c.commit()


def market_from_file(path):
    f = os.path.basename(path).upper()
    if "NSEFO" in f or "_FO" in f or "NFO" in f:
        return "FO"
    if "MCX" in f:
        return "MCX"
    if "BSE" in f:
        return "BSE"
    if "NSE" in f:
        return "NSE"
    return "UNKNOWN"


def file_date(path):
    f = os.path.basename(path).split("_")[0]
    try:
        return datetime.strptime(f, "%Y%m%d").date()
    except Exception:
        return None


def to_num(s):
    return pd.to_numeric(s, errors="coerce")


def load_csv(path):
    return pd.read_csv(path, low_memory=False)


def normalize_equity(df, exchange, path):
    d = file_date(path)

    if exchange == "NSE":
        out = pd.DataFrame()
        out["exchange"] = "NSE"
        out["symbol"] = df["SYMBOL"].astype(str).str.strip()
        out["trade_date"] = pd.to_datetime(df["TIMESTAMP"], errors="coerce", dayfirst=True).dt.date
        out["open"] = to_num(df["OPEN"])
        out["high"] = to_num(df["HIGH"])
        out["low"] = to_num(df["LOW"])
        out["close"] = to_num(df["CLOSE"])
        out["volume"] = to_num(df["TOTTRDQTY"]).fillna(0).astype("int64")
        out["source_file"] = os.path.basename(path)

    else:
        out = pd.DataFrame()
        out["exchange"] = "BSE"
        out["symbol"] = df["SC_NAME"].astype(str).str.strip()
        out["trade_date"] = d
        out["open"] = to_num(df["OPEN"])
        out["high"] = to_num(df["HIGH"])
        out["low"] = to_num(df["LOW"])
        out["close"] = to_num(df["CLOSE"])
        out["volume"] = to_num(df["NO_OF_SHRS"]).fillna(0).astype("int64")
        out["source_file"] = os.path.basename(path)

    out = out.dropna(subset=["symbol", "trade_date", "open", "high", "low", "close"])
    return out


def normalize_mcx(df, path):
    out = pd.DataFrame()
    out["exchange"] = "MCX"
    out["symbol"] = df["SYMBOL"].astype(str).str.strip()
    out["trade_date"] = pd.to_datetime(df["DATE"], errors="coerce", dayfirst=True).dt.date
    out["expiry"] = pd.to_datetime(
    df["EXPIRY_DATE"],
    errors="coerce",
    dayfirst=True
).dt.date
    out["expiry"] = out["expiry"].astype(object)
    out.loc[pd.isna(out["expiry"]), "expiry"] = out["trade_date"]
    out["open"] = to_num(df["OPEN"])
    out["high"] = to_num(df["HIGH"])
    out["low"] = to_num(df["LOW"])
    out["close"] = to_num(df["CLOSE"])
    out["volume"] = to_num(df["VOLUME_IN_LOTS"]).fillna(0).astype("int64")
    out["open_interest"] = to_num(df["OPEN_INTEREST_IN_LOTS"]).fillna(0).astype("int64")
    out["source_file"] = os.path.basename(path)

    out = out.dropna(subset=["symbol", "trade_date", "open", "high", "low", "close"])
    return out


def normalize_fo(df, path):
    d = file_date(path)

    cols = {c.upper(): c for c in df.columns}

    def col(*names):
        for n in names:
            if n in cols:
                return cols[n]
        return None

    symbol_c = col("SYMBOL", "CONTRACT_D", "CONTRACT")
    expiry_c = col("EXPIRY_DT", "EXPIRY_DATE", "EXPIRY")
    inst_c = col("INSTRUMENT", "INSTRUMENTTYPE", "INSTRUMENTNAME")
    opt_c = col("OPTION_TYP", "OPTIONTYPE", "OPTION_TYPE")
    strike_c = col("STRIKE_PR", "STRIKEPRICE", "STRIKE")
    open_c = col("OPEN", "OPEN_PRICE")
    high_c = col("HIGH", "HIGH_PRICE")
    low_c = col("LOW", "LOW_PRICE")
    close_c = col("CLOSE", "CLOSE_PRICE", "SETTLE_PR")
    volume_c = col("CONTRACTS", "VOLUME", "TOTTRDQTY")
    oi_c = col("OPEN_INT", "OPEN_INTEREST", "OI")

    needed = [symbol_c, open_c, high_c, low_c, close_c]
    if any(x is None for x in needed):
        return pd.DataFrame()

    out = pd.DataFrame()
    out["exchange"] = "NSEFO"
    out["symbol"] = df[symbol_c].astype(str).str.strip()
    out["trade_date"] = d
    if expiry_c:

        out["expiry"] = pd.to_datetime(
            df[expiry_c],
            errors="coerce",
            dayfirst=True
        ).dt.date

        out["expiry"] = out["expiry"].astype(object)
        out.loc[pd.isna(out["expiry"]), "expiry"] = out["trade_date"]

    else:
        out["expiry"] = None

    out["instrument"] = df[inst_c].astype(str).str.strip() if inst_c else ""
    out["option_type"] = df[opt_c].astype(str).str.strip() if opt_c else ""
    out["strike"] = to_num(df[strike_c]) if strike_c else 0.0
    out["open"] = to_num(df[open_c])
    out["high"] = to_num(df[high_c])
    out["low"] = to_num(df[low_c])
    out["close"] = to_num(df[close_c])
    out["volume"] = to_num(df[volume_c]).fillna(0).astype("int64") if volume_c else 0
    out["open_interest"] = to_num(df[oi_c]).fillna(0).astype("int64") if oi_c else 0
    out["source_file"] = os.path.basename(path)

    out = out.dropna(subset=["symbol", "trade_date", "open", "high", "low", "close"])
    return out


def insert_equity(df):
    if df.empty:
        return 0

    rows = list(df[[
        "exchange", "symbol", "trade_date", "open", "high", "low", "close", "volume", "source_file"
    ]].itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.equity_eod
    (exchange, symbol, trade_date, open, high, low, close, volume, source_file)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT DO NOTHING
    """

    with conn() as c:
        with c.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)
        c.commit()

    return len(rows)


def insert_mcx(df):
    if df.empty:
        return 0

    rows = list(df[[
        "exchange", "symbol", "trade_date", "expiry", "open", "high", "low", "close",
        "volume", "open_interest", "source_file"
    ]].itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.mcx_eod
    (exchange, symbol, trade_date, expiry, open, high, low, close, volume, open_interest, source_file)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT DO NOTHING
    """

    with conn() as c:
        with c.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)
        c.commit()

    return len(rows)


def insert_fo(df):
    if df.empty:
        return 0

    rows = list(df[[
        "exchange", "symbol", "trade_date", "expiry", "instrument", "option_type", "strike",
        "open", "high", "low", "close", "volume", "open_interest", "source_file"
    ]].itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.fo_eod
    (exchange, symbol, trade_date, expiry, instrument, option_type, strike,
     open, high, low, close, volume, open_interest, source_file)
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT DO NOTHING
    """

    with conn() as c:
        with c.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)
        c.commit()

    return len(rows)


def process(path):
    market = market_from_file(path)

    if already_done(path):
        print(f"SKIP DONE: {os.path.basename(path)}")
        return 0

    checkpoint(path, market, "RUNNING", 0, None)

    try:
        df = load_csv(path)

        if market in ("NSE", "BSE"):
            out = normalize_equity(df, market, path)
            n = insert_equity(out)

        elif market == "MCX":
            out = normalize_mcx(df, path)
            n = insert_mcx(out)

        elif market == "FO":
            out = normalize_fo(df, path)
            n = insert_fo(out)

        else:
            checkpoint(path, market, "UNKNOWN", 0, "unknown market")
            return 0

        checkpoint(path, market, "DONE", n, None)
        print(f"{market:5s} {os.path.basename(path)} rows={n}")
        return n

    except Exception as e:
        checkpoint(path, market, "FAILED", 0, str(e)[:500])
        print(f"FAILED {market} {path}: {e}")
        return 0


def main():
    setup()

    files = sorted(glob.glob(os.path.join(ROOT, "**", "*.csv"), recursive=True))
    print(f"TOTAL FILES: {len(files)}")

    total = 0

    for i, path in enumerate(files, 1):
        print(f"\n{i}/{len(files)}")
        total += process(path)

    print("\nDONE")
    print(f"TOTAL NEW ROWS ATTEMPTED: {total:,}")


if __name__ == "__main__":
    main()
