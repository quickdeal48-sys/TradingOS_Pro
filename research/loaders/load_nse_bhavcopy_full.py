#!/usr/bin/env python3

from pathlib import Path
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

ROOT = Path(
    "/mnt/e/ATUL+srn+book/"
    "nse-sec-bhavdata-full-master/"
    "nse-sec-bhavdata-full-master"
)

YEARS = ["2020", "2021", "2022", "2023", "2024", "2025"]

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

SQL = """
INSERT INTO research.nse_bhavcopy_full
(
    trade_date,
    symbol,
    series,
    isin,
    open_price,
    high_price,
    low_price,
    close_price,
    avg_price,
    volume,
    turnover,
    total_trades,
    delivery_qty,
    delivery_percent,
    vwap,
    market_type,
    source_file
)
VALUES %s
ON CONFLICT (trade_date, symbol, market_type)
DO NOTHING;
"""

REQUIRED = [
    "SYMBOL",
    "SERIES",
    "DATE1",
    "OPEN_PRICE",
    "HIGH_PRICE",
    "LOW_PRICE",
    "CLOSE_PRICE",
    "AVG_PRICE",
    "TTL_TRD_QNTY",
    "TURNOVER_LACS",
    "NO_OF_TRADES",
    "DELIV_QTY",
    "DELIV_PER",
]


def to_num(series):
    return pd.to_numeric(series.replace("-", pd.NA), errors="coerce")


def clean_file(csv_file):

    # Read either a real CSV or a mislabeled Excel file
    try:
        df = pd.read_csv(csv_file)

    except Exception:

        import zipfile

        if zipfile.is_zipfile(csv_file):
            print(f"Reading Excel file: {csv_file.name}")
            df = pd.read_excel(csv_file)
        else:
            raise

    df.columns = df.columns.str.strip().str.upper()

    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        print(f"SKIP missing columns: {csv_file.name} {missing}")
        return []

    df["SERIES"] = df["SERIES"].astype(str).str.strip()
    df = df[df["SERIES"].eq("EQ")].copy()

    if df.empty:
        return []

    df["TRADE_DATE"] = pd.to_datetime(
        df["DATE1"].astype(str).str.strip(),
        format="%d-%b-%Y",
        errors="coerce"
    ).dt.date

    for col in [
        "OPEN_PRICE",
        "HIGH_PRICE",
        "LOW_PRICE",
        "CLOSE_PRICE",
        "AVG_PRICE",
        "TTL_TRD_QNTY",
        "TURNOVER_LACS",
        "NO_OF_TRADES",
        "DELIV_QTY",
        "DELIV_PER",
    ]:
        df[col] = to_num(df[col])

    df = df.dropna(subset=["TRADE_DATE", "SYMBOL"])

    rows = []

    for r in df.itertuples(index=False):
        rows.append((
            r.TRADE_DATE,
            str(r.SYMBOL).strip(),
            str(r.SERIES).strip(),
            None,

            None if pd.isna(r.OPEN_PRICE) else float(r.OPEN_PRICE),
            None if pd.isna(r.HIGH_PRICE) else float(r.HIGH_PRICE),
            None if pd.isna(r.LOW_PRICE) else float(r.LOW_PRICE),
            None if pd.isna(r.CLOSE_PRICE) else float(r.CLOSE_PRICE),
            None if pd.isna(r.AVG_PRICE) else float(r.AVG_PRICE),

            None if pd.isna(r.TTL_TRD_QNTY) else int(r.TTL_TRD_QNTY),
            None if pd.isna(r.TURNOVER_LACS) else float(r.TURNOVER_LACS) * 100000,
            None if pd.isna(r.NO_OF_TRADES) else int(r.NO_OF_TRADES),

            None if pd.isna(r.DELIV_QTY) else int(r.DELIV_QTY),
            None if pd.isna(r.DELIV_PER) else float(r.DELIV_PER),

            None if pd.isna(r.AVG_PRICE) else float(r.AVG_PRICE),

            "EQ",
            csv_file.name,
        ))

    return rows


def main():
    conn = psycopg2.connect(**DB)
    cur = conn.cursor()

    total_files = 0
    total_rows = 0
    failed_files = 0

    for year in YEARS:
        year_folder = ROOT / year

        if not year_folder.exists():
            print(f"Missing folder: {year_folder}")
            continue

        csv_files = sorted(year_folder.glob("*.csv"))

        print()
        print("=" * 70)
        print(f"YEAR {year} | FILES {len(csv_files)}")
        print("=" * 70)

        for csv_file in csv_files:
            try:
                rows = clean_file(csv_file)

                if rows:
                    execute_values(cur, SQL, rows, page_size=5000)
                    conn.commit()
                    total_rows += len(rows)

                total_files += 1
                print(f"{csv_file.name:<45} {len(rows):>6} rows")

            except Exception as e:
                conn.rollback()
                failed_files += 1
                print(f"FAILED: {csv_file.name}")
                print(e)

    cur.close()
    conn.close()

    print()
    print("=" * 70)
    print("IMPORT COMPLETE")
    print("=" * 70)
    print(f"Files processed : {total_files}")
    print(f"Rows attempted  : {total_rows:,}")
    print(f"Failed files    : {failed_files}")
    print("=" * 70)


if __name__ == "__main__":
    main()
