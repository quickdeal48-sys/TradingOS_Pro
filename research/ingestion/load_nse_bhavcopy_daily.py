import os
import glob
import re
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

BASE_DIR = "/mnt/e/Trading/TradingOS_Pro/Samco_Extracted/csv"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

def parse_trade_date(x):
    if pd.isna(x):
        return pd.NaT

    s = str(x).strip()

    if s == "":
        return pd.NaT

    # normal dates: 16-Dec-21, 16-Dec-2021, 9/23/2024
    dt = pd.to_datetime(s, errors="coerce")
    if pd.notna(dt):
        return dt

    # Excel serial dates, e.g. 45470
    if s.isdigit():
        try:
            return pd.Timestamp("1899-12-30") + pd.to_timedelta(int(s), unit="D")
        except Exception:
            return pd.NaT

    return pd.NaT


def file_date_from_name(path):
    m = re.search(r"(\d{8})", os.path.basename(path))
    if not m:
        return None

    return pd.to_datetime(
        m.group(1),
        format="%Y%m%d",
        errors="coerce"
    ).date()


conn = psycopg2.connect(**DB)
cur = conn.cursor()

files = sorted(
    glob.glob(
        BASE_DIR + "/**/*_NSE.csv",
        recursive=True
    )
)

print("Files:", len(files))

sql = """
INSERT INTO research.nse_bhavcopy_daily
(
    symbol,
    isin,
    trade_date,
    open,
    high,
    low,
    close,
    volume,
    turnover,
    total_trades,
    vwap
)
VALUES %s
ON CONFLICT DO NOTHING
"""

total = 0
bad_files = 0

for i, f in enumerate(files, 1):

    try:
        df = pd.read_csv(f)

        df.columns = [
            c.strip().upper()
            for c in df.columns
        ]

        required = [
            "SYMBOL",
            "SERIES",
            "OPEN",
            "HIGH",
            "LOW",
            "CLOSE",
            "TOTTRDQTY",
            "TOTTRDVAL",
            "TIMESTAMP",
            "TOTALTRADES",
            "ISIN",
        ]

        missing = [
            c for c in required
            if c not in df.columns
        ]

        if missing:
            print(f"⚠️ Missing columns in {os.path.basename(f)}: {missing}")
            bad_files += 1
            continue

        df = df[
            df["SERIES"].astype(str)
            .str.strip()
            .eq("EQ")
        ].copy()

        if df.empty:
            continue

        # Parse TIMESTAMP using multiple formats
        parsed_dates = df["TIMESTAMP"].apply(parse_trade_date)

        # Fill genuine blank/NaN TIMESTAMP using date from filename
        fallback_date = file_date_from_name(f)

        if fallback_date is not None:
            parsed_dates = parsed_dates.fillna(
                pd.Timestamp(fallback_date)
            )

        df["trade_date"] = parsed_dates.dt.date

        bad_dates = df["trade_date"].isna().sum()

        if bad_dates > 0:
            print(
                f"⚠️ Remaining bad dates: {bad_dates} in {os.path.basename(f)}"
            )
            bad_files += 1

        df = df.dropna(subset=["trade_date"])

        if df.empty:
            continue

        for c in [
            "OPEN",
            "HIGH",
            "LOW",
            "CLOSE",
            "TOTTRDQTY",
            "TOTTRDVAL",
            "TOTALTRADES",
        ]:
            df[c] = pd.to_numeric(
                df[c],
                errors="coerce"
            )

        df["vwap"] = (
            df["TOTTRDVAL"]
            / df["TOTTRDQTY"].replace(0, pd.NA)
        )

        rows = []

        for r in df.itertuples(index=False):

            rows.append((
                str(r.SYMBOL).strip(),
                str(r.ISIN).strip(),
                r.trade_date,

                None if pd.isna(r.OPEN)
                else float(r.OPEN),

                None if pd.isna(r.HIGH)
                else float(r.HIGH),

                None if pd.isna(r.LOW)
                else float(r.LOW),

                None if pd.isna(r.CLOSE)
                else float(r.CLOSE),

                None if pd.isna(r.TOTTRDQTY)
                else int(r.TOTTRDQTY),

                None if pd.isna(r.TOTTRDVAL)
                else float(r.TOTTRDVAL),

                None if pd.isna(r.TOTALTRADES)
                else int(r.TOTALTRADES),

                None if pd.isna(r.vwap)
                else float(r.vwap),
            ))

        if rows:
            execute_values(
                cur,
                sql,
                rows,
                page_size=5000
            )

            conn.commit()
            total += len(rows)

        if i % 100 == 0:
            print(
                f"{i}/{len(files)} files | rows={total:,}"
            )

    except Exception as e:
        conn.rollback()
        bad_files += 1
        print(f"❌ ERROR in {os.path.basename(f)}")
        print(e)

cur.close()
conn.close()

print()
print(f"DONE rows: {total:,}")
print(f"BAD FILES : {bad_files}")

