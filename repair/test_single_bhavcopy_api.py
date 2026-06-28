#!/usr/bin/env python3

import io
import argparse
import requests
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "*/*",
    "Referer": "https://www.nseindia.com/all-reports",
    "X-Requested-With": "XMLHttpRequest",
}


def get_session():
    s = requests.Session()
    s.headers.update(HEADERS)

    print("Connecting to NSE...")

    s.get(
        "https://www.nseindia.com",
        timeout=20
    )

    return s


def download_csv(session, date_str):

    archives = (
        '[{"name":"Full Bhavcopy and Security Deliverable data",'
        '"type":"daily-reports",'
        '"category":"capital-market",'
        '"section":"equities"}]'
    )

    url = "https://www.nseindia.com/api/reports"

    params = {
        "archives": archives,
        "date": date_str,
        "type": "equities",
        "mode": "single",
    }

    print(f"Downloading {date_str} ...")

    print("\n================ REQUEST ================")
    print("Parameters:")
    print(params)

    r = session.get(
        url,
        params=params,
        timeout=60,
    )

    print("\nFinal URL:")
    print(r.url)

    print("\nHTTP:", r.status_code)
    print("=========================================\n")

    if r.status_code != 200:
        raise RuntimeError(r.text)

    text = r.text.strip()

    if not text.startswith("SYMBOL"):
        raise RuntimeError(text[:500])

    df = pd.read_csv(io.StringIO(text))
    df.columns = df.columns.str.strip()

    print(f"Downloaded rows : {len(df)}")

    return df
def normalize(df):

    print("Filtering EQ and SM...")

    df["SERIES"] = df["SERIES"].astype(str).str.strip()

    df = df[df["SERIES"].isin(["EQ", "SM"])].copy()

    print(f"EQ/SM rows      : {len(df)}")

    print(df["DATE1"].head(10).tolist())

    df["TRADE_DATE"] = pd.to_datetime(
        df["DATE1"].astype(str).str.strip(),
        errors="coerce"
    ).dt.date

    print(df["TRADE_DATE"].head(10).tolist())

    numeric_cols = [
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

    for c in numeric_cols:
        df[c] = pd.to_numeric(
            df[c].replace("-", pd.NA),
            errors="coerce"
        )

    df = df.dropna(
        subset=[
            "TRADE_DATE",
            "SYMBOL",
        ]
    )

    print(f"Valid rows      : {len(df)}")

    return df


def insert_db(df):

    conn = psycopg2.connect(**DB)

    cur = conn.cursor()

    rows = []

    for r in df.itertuples(index=False):

        rows.append((
            r.TRADE_DATE,
            r.SYMBOL.strip(),
            r.SERIES.strip(),


            "CASH",
            "NSE_API",


            None,

            float(r.OPEN_PRICE) if pd.notna(r.OPEN_PRICE) else None,
            float(r.HIGH_PRICE) if pd.notna(r.HIGH_PRICE) else None,
            float(r.LOW_PRICE) if pd.notna(r.LOW_PRICE) else None,
            float(r.CLOSE_PRICE) if pd.notna(r.CLOSE_PRICE) else None,
            float(r.AVG_PRICE) if pd.notna(r.AVG_PRICE) else None,

            int(r.TTL_TRD_QNTY) if pd.notna(r.TTL_TRD_QNTY) else None,
            float(r.TURNOVER_LACS) * 100000 if pd.notna(r.TURNOVER_LACS) else None,
            int(r.NO_OF_TRADES) if pd.notna(r.NO_OF_TRADES) else None,

            int(r.DELIV_QTY) if pd.notna(r.DELIV_QTY) else None,
            float(r.DELIV_PER) if pd.notna(r.DELIV_PER) else None,
        ))

    print(f"Inserting rows  : {len(rows)}")

    sql = """
    INSERT INTO research.nse_bhavcopy_full
    (
        trade_date,
        symbol,
        series,
        market_type,
        source_file,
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
        delivery_percent

    )
    VALUES %s
    ON CONFLICT (trade_date, symbol, market_type)
    DO NOTHING;
    """

    execute_values(
        cur,
        sql,
        rows,
        page_size=1000
    )

    conn.commit()

    print("Insert complete.")

    cur.close()
    conn.close()
def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "--date",
        required=True,
        help="Date in YYYY-MM-DD format"
    )

    args = parser.parse_args()

    try:

        d = pd.to_datetime(args.date)

        nse_date = d.strftime("%d-%b-%Y")

        session = get_session()

        df = download_csv(session, nse_date)

        df = normalize(df)

        insert_db(df)

        print("\n===================================")
        print("TEST COMPLETED SUCCESSFULLY")
        print("===================================")

    except Exception as e:

        print("\nFAILED")
        print(e)


if __name__ == "__main__":
    main()
