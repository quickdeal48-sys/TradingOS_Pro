import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch
from datetime import datetime

ROOT = "/mnt/e/Trading/Samco_Extracted/csv"

DB = {
    "host": "/var/run/postgresql",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres"
}

BATCH_SIZE = 5000


def get_conn():
    return psycopg2.connect(**DB)


def detect_market(fname):
    u = fname.upper()

    if "MCX" in u:
        return "MCX"

    if "FO" in u or "NFO" in u:
        return "FO"

    if "BSE" in u:
        return "BSE"

    return "NSE"


def normalize_columns(df):

    cols = {}

    for c in df.columns:

        x = c.strip().upper()

        # COMMON
        if x in ["SYMBOL"]:
            cols[c] = "symbol"

        elif x in ["OPEN"]:
            cols[c] = "open"

        elif x in ["HIGH"]:
            cols[c] = "high"

        elif x in ["LOW"]:
            cols[c] = "low"

        elif x in ["CLOSE"]:
            cols[c] = "close"

        # NSE
        elif x == "TOTTRDQTY":
            cols[c] = "volume"

        elif x == "TIMESTAMP":
            cols[c] = "trade_date"

        # BSE
        elif x == "SC_NAME":
            cols[c] = "symbol"

        elif x == "NO_OF_SHRS":
            cols[c] = "volume"

        elif x == "TDCLOINDI":
            cols[c] = "trade_date"

        # MCX
        elif x == "DATE":
            cols[c] = "trade_date"

        elif x == "EXPIRY_DATE":
            cols[c] = "expiry"

        elif x == "OPTIONTYPE":
            cols[c] = "option_type"

        elif x == "STRIKEPRICE":
            cols[c] = "strike"

        elif x == "INSTRUMENTNAME":
            cols[c] = "instrument"

        elif x == "OPEN_INTEREST_IN_LOTS":
            cols[c] = "open_interest"

        elif x == "VOLUME_IN_LOTS":
            cols[c] = "volume"

    df = df.rename(columns=cols)

    return df


def insert_equity(df, exchange, source_file):

    required = [
        "symbol",
        "trade_date",
        "open",
        "high",
        "low",
        "close"
    ]

    for c in required:
        if c not in df.columns:
            return 0

    df["exchange"] = exchange
    df["source_file"] = source_file

    if "volume" not in df.columns:
        df["volume"] = 0

    df = df[[
        "exchange",
        "symbol",
        "trade_date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "source_file"
    ]]

    rows = list(df.itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.equity_eod
    (
        exchange,
        symbol,
        trade_date,
        open,
        high,
        low,
        close,
        volume,
        source_file
    )
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT DO NOTHING
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)

    return len(rows)


def insert_mcx(df, source_file):

    required = [
        "symbol",
        "trade_date",
        "open",
        "high",
        "low",
        "close"
    ]

    for c in required:
        if c not in df.columns:
            return 0

    df["exchange"] = "MCX"
    df["source_file"] = source_file

    if "volume" not in df.columns:
        df["volume"] = 0

    if "open_interest" not in df.columns:
        df["open_interest"] = 0

    if "expiry" not in df.columns:
        df["expiry"] = pd.NaT

    df = df[[
        "exchange",
        "symbol",
        "trade_date",
        "expiry",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "open_interest",
        "source_file"
    ]]

    rows = list(df.itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.mcx_eod
    (
        exchange,
        symbol,
        trade_date,
        expiry,
        open,
        high,
        low,
        close,
        volume,
        open_interest,
        source_file
    )
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT DO NOTHING
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)

    return len(rows)


def process_file(path):

    fname = os.path.basename(path)
    # derive trade date from filename
    file_date = None

    try:
        base = fname.split("_")[0]
        file_date = datetime.strptime(base, "%Y%m%d").date()
    except:
        pass

    market = detect_market(fname)

    print(f"\n[{market}] {fname}")

    try:
        df = pd.read_csv(path)

    except Exception as e:
        print("READ FAIL:", e)
        return 0

    if len(df) == 0:
        return 0

    df = normalize_columns(df)

    if "trade_date" in df.columns:
        df["trade_date"] = pd.to_datetime(
            df["trade_date"],
            errors="coerce",
            dayfirst=True
        ).dt.date

    # fallback from filename
    if "trade_date" not in df.columns or df["trade_date"].isna().all():
        df["trade_date"] = file_date

    if "expiry" in df.columns:
        df["expiry"] = pd.to_datetime(
            df["expiry"],
            errors="coerce",
            dayfirst=True
        ).dt.date

    inserted = 0

    if market == "MCX":
        inserted = insert_mcx(df, fname)

    else:
        inserted = insert_equity(df, market, fname)

    print(f"Inserted: {inserted}")

    return inserted


def main():

    files = glob.glob(ROOT + "/**/*.csv", recursive=True)

    files = sorted(files)

    print(f"TOTAL FILES: {len(files)}")

    total = 0

    for i, f in enumerate(files, 1):



        print(f"\n{i}/{len(files)}")

        try:
            total += process_file(f)

        except Exception as e:
            print("FAILED:", f)
            print(e)

    print("\nDONE")
    print("TOTAL INSERTED:", total)


if __name__ == "__main__":
    main()
