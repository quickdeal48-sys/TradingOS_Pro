import os
import glob
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

ROOT = "/mnt/e/Trading/INDEX"

DB = {
    "host": "/var/run/postgresql",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres"
}

BATCH_SIZE = 5000


def conn():
    return psycopg2.connect(**DB)


def normalize_columns(df):
    df.columns = [c.strip().lower() for c in df.columns]
    return df


def detect_index_name(path):
    name = os.path.basename(path)

    name = name.replace(".xlsx", "")
    name = name.replace(".xls", "")
    name = name.replace(".csv", "")

    return name.upper()


def load_file(path):

    if path.lower().endswith(".csv"):
        df = pd.read_csv(path)

    else:
        df = pd.read_excel(path)

    return normalize_columns(df)


def process(path):

    print(f"\nProcessing: {path}")

    index_name = detect_index_name(path)

    print("DETECTED INDEX:", index_name)

    df = load_file(path)

    required = ["date", "open", "high", "low", "close"]

    for r in required:
        if r not in df.columns:
            print(f"Missing column: {r}")
            return 0

    out = pd.DataFrame()
    print("DETECTED INDEX:", index_name)

    out["index_name"] = str(index_name).strip().upper()
    out["trade_date"] = pd.to_datetime(
        df["date"],
        errors="coerce",
        dayfirst=True
    ).dt.date

    out["open"] = pd.to_numeric(df["open"], errors="coerce")
    out["high"] = pd.to_numeric(df["high"], errors="coerce")
    out["low"] = pd.to_numeric(df["low"], errors="coerce")
    out["close"] = pd.to_numeric(df["close"], errors="coerce")

    if "volume" in df.columns:
        out["volume"] = pd.to_numeric(
            df["volume"],
            errors="coerce"
        ).fillna(0).astype("int64")
    else:
        out["volume"] = 0

    if "turnover" in df.columns:
        out["turnover"] = pd.to_numeric(
            df["turnover"],
            errors="coerce"
        )
    else:
        out["turnover"] = 0

    out["source_file"] = os.path.basename(path)
    out["index_name"] = out["index_name"].fillna(index_name)

    out = out.dropna(
        subset=["trade_date", "open", "high", "low", "close"]
    )

    rows = list(
        out[[
            "index_name",
            "trade_date",
            "open",
            "high",
            "low",
            "close",
            "volume",
            "turnover",
            "source_file"
        ]].itertuples(index=False, name=None)
    )

    sql = """
    INSERT INTO research.index_eod
    (
        index_name,
        trade_date,
        open,
        high,
        low,
        close,
        volume,
        turnover,
        source_file
    )
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
    ON CONFLICT DO NOTHING
    """

    with conn() as c:
        with c.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)
        c.commit()

    print(f"Inserted: {len(rows)}")

    return len(rows)


def main():

    files = glob.glob(os.path.join(ROOT, "**", "*.xlsx"), recursive=True)
    files += glob.glob(os.path.join(ROOT, "**", "*.xls"), recursive=True)
    files += glob.glob(os.path.join(ROOT, "**", "*.csv"), recursive=True)

    print(f"TOTAL FILES: {len(files)}")

    total = 0

    for f in sorted(files):
        try:
            total += process(f)

        except Exception as e:
            print(f"FAILED: {f}")
            print(e)

    print("\nDONE")
    print(f"TOTAL INSERTED: {total:,}")


if __name__ == "__main__":
    main()
