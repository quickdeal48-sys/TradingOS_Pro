#!/usr/bin/env python3

import io
import time
import argparse
from datetime import date

import pandas as pd
import requests
import psycopg2
from psycopg2.extras import execute_values
import zipfile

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

MIN_ROWS = 1000
SLEEP_SECONDS = 0.8


def connect_db():
    return psycopg2.connect(**DB)


def get_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    print("Connecting to NSE...")
    s.get("https://www.nseindia.com", timeout=20)
    return s


def get_missing_dates(conn, start_date, end_date, min_rows):
    sql = """
    WITH trading_days AS (
        SELECT DISTINCT trade_date
        FROM research.equity_adj_eod
        WHERE trade_date BETWEEN %s AND %s
    ),
    bhav_counts AS (
        SELECT trade_date, COUNT(*) AS rows
        FROM research.nse_bhavcopy_full
        GROUP BY trade_date
    )
    SELECT t.trade_date
    FROM trading_days t
    LEFT JOIN bhav_counts b
        ON t.trade_date = b.trade_date
    WHERE COALESCE(b.rows, 0) < %s
    ORDER BY t.trade_date;
    """

    df = pd.read_sql(sql, conn, params=(start_date, end_date, min_rows))
    return df["trade_date"].tolist()


def download_bhavcopy(session, trade_date):
    date_str = pd.to_datetime(trade_date).strftime("%d-%b-%Y")

    params = {
        "archives": '[{"name":"Full Bhavcopy and Security Deliverable data","type":"daily-reports","category":"capital-market","section":"equities"}]',
        "date": date_str,
        "type": "equities",
        "mode": "single",
    }

    print(f"\nDownloading {date_str} ...")

    r = session.get(
        "https://www.nseindia.com/api/reports",
        params=params,
        timeout=60,
    )

    print("HTTP:", r.status_code)


    if r.status_code != 200:
        raise RuntimeError(f"HTTP {r.status_code}")

    # Handle Excel workbook returned by NSE
    if r.content[:2] == b"PK":

    print("Format : Excel (.xlsx)")

        df = pd.read_excel(
            io.BytesIO(r.content),
            engine="openpyxl"
        )



    else:

        print("Format : CSV")

        text = r.text.strip()

        if not text.startswith("SYMBOL"):
            raise RuntimeError(text[:300])

        df = pd.read_csv(io.StringIO(text))

    df.columns = [c.strip() for c in df.columns]

    print("Downloaded rows :", len(df))

    return df


def clean_number(s):
    return pd.to_numeric(
        s.astype(str).str.replace(",", "", regex=False).str.strip().replace("-", pd.NA),
        errors="coerce",
    )


def normalize(df, requested_date):
    df["SERIES"] = df["SERIES"].astype(str).str.strip()
    df = df[df["SERIES"].isin(["EQ", "SM"])].copy()

    print("EQ/SM rows      :", len(df))

    if df.empty:
        return pd.DataFrame()

    df["TRADE_DATE"] = pd.to_datetime(
        df["DATE1"].astype(str).str.strip(),
        format="%d-%b-%Y",
        errors="coerce",
    ).dt.date

    returned_date = df["TRADE_DATE"].dropna().iloc[0]

    if returned_date != requested_date:
        raise RuntimeError(
            f"Wrong archive returned. Requested={requested_date}, Returned={returned_date}"
        )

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
        df[col] = clean_number(df[col])

    df = df.dropna(subset=["TRADE_DATE", "SYMBOL", "CLOSE_PRICE"])

    print("Valid rows      :", len(df))

    return df


def insert_df(conn, df, trade_date):
    if df.empty:
        return 0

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
            f"NSE_API_{trade_date}.csv",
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
    DO NOTHING;
    """

    with conn.cursor() as cur:
        execute_values(cur, sql, rows, page_size=5000)

    conn.commit()

    return len(rows)


def count_db_rows(conn, trade_date):
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT COUNT(*)
            FROM research.nse_bhavcopy_full
            WHERE trade_date = %s
            """,
            (trade_date,),
        )
        return cur.fetchone()[0]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--start", default="2019-10-01")
    parser.add_argument("--end", default=str(date.today()))
    parser.add_argument("--min-rows", type=int, default=MIN_ROWS)

    args = parser.parse_args()

    start_date = pd.to_datetime(args.start).date()
    end_date = pd.to_datetime(args.end).date()

    conn = connect_db()

    missing_dates = get_missing_dates(
        conn,
        start_date,
        end_date,
        args.min_rows,
    )

    print("\n===================================")
    print("TradingOS Bhavcopy Repair")
    print("===================================")
    print("Start date     :", start_date)
    print("End date       :", end_date)
    print("Missing dates  :", len(missing_dates))
    print("===================================")

    if not missing_dates:
        print("No missing Bhavcopy dates found.")
        conn.close()
        return

    session = get_session()

    log = []
    total_inserted = 0

    for i, d in enumerate(missing_dates, 1):
        print("\n-----------------------------------")
        print(f"[{i}/{len(missing_dates)}] {d}")
        print("-----------------------------------")

        try:
            df = download_bhavcopy(session, d)
            norm = normalize(df, d)
            attempted = insert_df(conn, norm, d)
            db_rows = count_db_rows(conn, d)

            total_inserted += attempted

            print("Attempted rows :", attempted)
            print("DB rows now    :", db_rows)
            print("Status         : OK")

            log.append({
                "trade_date": d,
                "status": "OK",
                "downloaded_rows": len(df),
                "attempted_rows": attempted,
                "db_rows": db_rows,
                "error": "",
            })

        except Exception as e:
            print("Status         : FAILED")
            print("Error          :", e)

            log.append({
                "trade_date": d,
                "status": "FAILED",
                "downloaded_rows": 0,
                "attempted_rows": 0,
                "db_rows": count_db_rows(conn, d),
                "error": str(e),
            })

        time.sleep(SLEEP_SECONDS)

    conn.close()

    pd.DataFrame(log).to_csv(
        "repair_missing_bhavcopies_log.csv",
        index=False,
    )

    print("\n===================================")
    print("REPAIR COMPLETE")
    print("===================================")
    print("Dates processed :", len(missing_dates))
    print("Rows attempted  :", total_inserted)
    print("Log file        : repair_missing_bhavcopies_log.csv")
    print("===================================")


if __name__ == "__main__":
    main()
