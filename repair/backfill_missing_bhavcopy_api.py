#!/usr/bin/env python3

import io
import sys
import time
import argparse
from datetime import datetime, timedelta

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


START_DATE = "2019-10-01"
SLEEP_SECONDS = 0.8


def connect_db():
    return psycopg2.connect(**DB)


def get_session():
    s = requests.Session()
    s.headers.update(HEADERS)

    print("Connecting to NSE...")

    s.get(
        "https://www.nseindia.com",
        timeout=20
    )

    return s


def daterange(start_date, end_date):
    d = start_date

    while d <= end_date:
        yield d
        d += timedelta(days=1)


def is_weekend(d):
    return d.weekday() >= 5
def download_bhavcopy(session, trade_date):

    date_str = trade_date.strftime("%d-%b-%Y")

    print(f"\nDownloading {date_str} ...")

    params = {
        "archives": '[{"name":"Full Bhavcopy and Security Deliverable data","type":"daily-reports","category":"capital-market","section":"equities"}]',
        "date": date_str,
        "type": "equities",
        "mode": "single",
    }

    r = session.get(
        "https://www.nseindia.com/api/reports",
        params=params,
        timeout=60,
    )

    print("HTTP:", r.status_code)
    print("Content-Type :", r.headers.get("Content-Type"))
    print("Content-Disposition :", r.headers.get("Content-Disposition"))
    print("First 20 bytes :", r.content[:20])


    if r.status_code != 200:
        return None

    if not r.text.startswith("SYMBOL"):
        print("Invalid response")
        return None

    df = pd.read_csv(io.StringIO(r.text))

    df.columns = [c.strip() for c in df.columns]


    print("Downloaded rows :", len(df))

    return df


def normalize(df, requested_date):


    df["SERIES"] = df["SERIES"].astype(str).str.strip()
    df = df[df["SERIES"].isin(["EQ", "SM"])].copy()

    print("EQ/SM rows      :", len(df))

    df["DATE1"] = pd.to_datetime(
        df["DATE1"].astype(str).str.strip(),
        format="%d-%b-%Y"
    ).dt.date

    returned_date = df["DATE1"].iloc[0]

    if returned_date != requested_date:

        print("\nERROR")
        print("Requested :", requested_date)
        print("Returned  :", returned_date)
        print("Skipping this date.")

        return pd.DataFrame()

    df["TTL_TRD_QNTY"] = (
        df["TTL_TRD_QNTY"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .astype("int64")
    )

    df["TURNOVER_LACS"] = (
        df["TURNOVER_LACS"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .astype(float)
    )

    df["NO_OF_TRADES"] = (
        df["NO_OF_TRADES"]
        .astype(str)
        .str.replace(",", "", regex=False)
        .astype("int64")
    )

    df["DELIV_QTY"] = (
        df["DELIV_QTY"]
        .replace("-", 0)
        .astype(str)
        .str.replace(",", "", regex=False)
        .astype(float)
        .fillna(0)
        .astype("int64")
    )

    df["DELIV_PER"] = pd.to_numeric(
        df["DELIV_PER"].replace("-", None),
        errors="coerce"
    )

    print("Valid rows      :", len(df))

    return df
def insert_df(conn, df):

    if df.empty:
        return 0

    rows = []

    for _, r in df.iterrows():

        rows.append((
            r["DATE1"],
            r["SYMBOL"].strip(),
            r["SERIES"].strip(),
            None,
            r["OPEN_PRICE"],
            r["HIGH_PRICE"],
            r["LOW_PRICE"],
            r["CLOSE_PRICE"],
            r["AVG_PRICE"],
            int(r["TTL_TRD_QNTY"]),
            r["TURNOVER_LACS"],
            int(r["NO_OF_TRADES"]),
            int(r["DELIV_QTY"]),
            r["DELIV_PER"],
            r["AVG_PRICE"],
            "NSE",
            "NSE API"
        ))

    sql = """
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
    DO NOTHING
    """

    cur = conn.cursor()

    execute_values(
        cur,
        sql,
        rows,
        page_size=1000
    )

    conn.commit()

    cur.close()

    return len(rows)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument("--start", required=True)
    parser.add_argument("--end", required=True)

    args = parser.parse_args()

    start = datetime.strptime(args.start, "%Y-%m-%d").date()
    end = datetime.strptime(args.end, "%Y-%m-%d").date()

    session = get_session()

    conn = connect_db()

    failed = []

    total = 0

    for d in daterange(start, end):

        if is_weekend(d):
            continue

        try:

            df = download_bhavcopy(session, d)

            if df is None:
                failed.append(d)
                continue

            df = normalize(df, d)

            if df.empty:
                failed.append(d)
                continue

            inserted = insert_df(conn, df)

            total += inserted

            print("Inserted :", inserted)

        except Exception as e:

            print("FAILED:", e)

            failed.append(d)

        time.sleep(SLEEP_SECONDS)

    conn.close()

    print("\n==============================")
    print("BACKFILL COMPLETE")
    print("==============================")
    print("Rows inserted :", total)
    print("Failed dates  :", len(failed))

    if failed:

        pd.DataFrame(
            {"trade_date": failed}
        ).to_csv(
            "failed_dates.csv",
            index=False
        )

        print("failed_dates.csv written")


if __name__ == "__main__":
    main()

