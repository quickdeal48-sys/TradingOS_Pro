import pandas as pd
import psycopg2
from pathlib import Path
from psycopg2.extras import execute_batch

DB = {
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
    "host": "127.0.0.1",
    "port": 5433
}

INDEX_DIR = Path("/mnt/e/ATUL INDEX")

INDEX_NAME_MAP = {
    "NIFTY100 QUALITY 30": "NIFTY100 QUALTY30",
    "NIFTY200 QUALITY 30": "NIFTY200 QUALTY30",

    "NIFTY100 QUALTY30": "NIFTY100 QUALTY30",
    "NIFTY200 QUALTY30": "NIFTY200 QUALTY30",

    "NIFTY MIDCAP 150": "NIFTY MIDCAP 150",
    "NIFTY SMLCAP 250": "NIFTY SMLCAP 250",
    "NIFTY MIDSML 400": "NIFTY MIDSML 400",
    "NIFTY SERV SECTOR": "NIFTY SERV SECTOR",
    "NIFTY MID LIQ 15": "NIFTY MID LIQ 15",
    "NIFTY ALPHA 50": "NIFTY ALPHA 50"
}

conn = psycopg2.connect(**DB)
cur = conn.cursor()

sql = """
INSERT INTO research.index_eod
(
    trade_date,
    index_name,
    open,
    high,
    low,
    close
)
VALUES (%s,%s,%s,%s,%s,%s)
ON CONFLICT DO NOTHING
"""

total_rows = 0

for file in INDEX_DIR.glob("*.csv"):

    try:

        raw_name = file.stem.split("-")[0].strip()

        index_name = INDEX_NAME_MAP.get(
            raw_name,
            raw_name
        )

        print(f"\nLoading: {index_name}")

        df = pd.read_csv(file)

        df.columns = [
            c.strip().replace("\ufeff", "")
            for c in df.columns
        ]

        if "Date" not in df.columns:
            print("Skipping (no Date column)")
            continue

        df["trade_date"] = pd.to_datetime(
            df["Date"],
            format="%d-%b-%Y",
            errors="coerce"
        ).dt.date

        df = df.dropna(subset=["trade_date"])

        rows = []

        for _, r in df.iterrows():

            rows.append(
                (
                    r["trade_date"],
                    index_name,
                    float(r["Open"]),
                    float(r["High"]),
                    float(r["Low"]),
                    float(r["Close"])
                )
            )

        execute_batch(
            cur,
            sql,
            rows,
            page_size=1000
        )

        conn.commit()

        print(
            f"Inserted {len(rows)} rows"
        )

        total_rows += len(rows)

    except Exception as e:

        print(f"ERROR: {file.name}")
        print(e)

cur.close()
conn.close()

print("\n====================")
print("IMPORT COMPLETE")
print("TOTAL ROWS:", total_rows)
print("====================")
