import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

ROOT = "/mnt/e/Trading/EOD VWAP"

DB = {
    "host": "/var/run/postgresql",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres"
}

BATCH_SIZE = 5000


def to_num(x):
    return pd.to_numeric(x, errors="coerce")


def get_conn():
    return psycopg2.connect(**DB)


def normalize(df, path):

    cols = {c.upper().strip(): c for c in df.columns}

    def col(*names):
        for n in names:
            if n.upper() in cols:
                return cols[n.upper()]
        return None

    date_c = col("DATE")
    symbol_c = col("SYMBOL")
    series_c = col("SERIES")

    prev_c = col("PREVCLOSE", "PREV CLOSE")
    open_c = col("OPEN")
    high_c = col("HIGH")
    low_c = col("LOW")
    last_c = col("LAST")
    close_c = col("CLOSE")

    vwap_c = col("VWAP")

    vol_c = col("VOLUME")
    turn_c = col("TURNOVER")
    trades_c = col("TRADES")

    deliv_c = col("DELIVERABLE")
    deliv_pct_c = col("DELIVPER", "DELIVERABLE %")

    if not date_c or not symbol_c:
        return pd.DataFrame()

    out = pd.DataFrame()

    out["symbol"] = df[symbol_c].astype(str).str.strip()
    out["series"] = df[series_c].astype(str).str.strip() if series_c else ""

    out["trade_date"] = pd.to_datetime(
        df[date_c],
        errors="coerce"
    ).dt.date

    out["prev_close"] = to_num(df[prev_c]) if prev_c else None

    out["open"] = to_num(df[open_c]) if open_c else None
    out["high"] = to_num(df[high_c]) if high_c else None
    out["low"] = to_num(df[low_c]) if low_c else None
    out["last"] = to_num(df[last_c]) if last_c else None
    out["close"] = to_num(df[close_c]) if close_c else None

    out["vwap"] = to_num(df[vwap_c]) if vwap_c else None

    out["volume"] = to_num(df[vol_c]).fillna(0).astype("int64") if vol_c else 0

    out["turnover"] = to_num(df[turn_c]) if turn_c else None

    out["trades"] = to_num(df[trades_c]).fillna(0).astype("int64") if trades_c else 0

    out["deliverable_qty"] = (
        to_num(df[deliv_c]).fillna(0).astype("int64")
        if deliv_c else 0
    )

    out["deliverable_pct"] = (
        to_num(df[deliv_pct_c])
        if deliv_pct_c else None
    )

    out["source_file"] = os.path.basename(path)

    out = out.dropna(
        subset=["symbol", "trade_date", "close"]
    )

    return out


def insert_df(df):

    if df.empty:
        return 0

    rows = list(df[[
        "symbol",
        "series",
        "trade_date",
        "prev_close",
        "open",
        "high",
        "low",
        "last",
        "close",
        "vwap",
        "volume",
        "turnover",
        "trades",
        "deliverable_qty",
        "deliverable_pct",
        "source_file"
    ]].itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.equity_vwap_eod (

        symbol,
        series,
        trade_date,

        prev_close,

        open,
        high,
        low,
        last,
        close,

        vwap,

        volume,
        turnover,
        trades,

        deliverable_qty,
        deliverable_pct,

        source_file

    )
    VALUES (
        %s,%s,%s,%s,
        %s,%s,%s,%s,%s,
        %s,
        %s,%s,%s,
        %s,%s,
        %s
    )
    ON CONFLICT (symbol, trade_date)
    DO NOTHING
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)

    return len(rows)


def process_file(path):

    try:

        print(f"\nProcessing: {path}")

        df = pd.read_csv(path)

        norm = normalize(df, path)

        inserted = insert_df(norm)

        print(f"Inserted: {inserted}")

        return inserted

    except Exception as e:

        print(f"FAILED: {path}")
        print(e)

        return 0


def main():

    files = glob.glob(ROOT + "/**/*.csv", recursive=True)

    print(f"TOTAL FILES: {len(files)}")

    total = 0

    for f in sorted(files):

        total += process_file(f)

    print("\nDONE")
    print("TOTAL INSERTED:", total)


if __name__ == "__main__":
    main()
