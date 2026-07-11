import time
import json
import pandas as pd
import requests
import psycopg2
from datetime import date, datetime
from psycopg2.extras import execute_values, Json

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

BASE_URL = "https://www.nseindia.com/api/historicalOR/generateSecurityWiseHistoricalData"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/149.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-GB,en;q=0.9",
    "Referer": "https://www.nseindia.com/report-detail/eq_security",
}

START_YEAR = 1996
from datetime import datetime
from dateutil.relativedelta import relativedelta

def generate_monthly_windows(start_year=1996):

    windows = []

    start = datetime(start_year, 1, 1)
    today = datetime.today()

    while start <= today:

        end = start + relativedelta(months=1) - relativedelta(days=1)

        if end > today:
            end = today

        windows.append((
            start.strftime("%d-%m-%Y"),
            end.strftime("%d-%m-%Y")
        ))

        start = end + relativedelta(days=1)

    return windows


WINDOWS = generate_monthly_windows()

TABLE = "research.nse_security_history_v2"
REQUEST_DELAY = 0.8
def get_connection():
    return psycopg2.connect(**DB)
def get_session():

    session = requests.Session()

    session.headers.update(HEADERS)

    print("Connecting to NSE...")

    session.get("https://www.nseindia.com/", timeout=30)

    time.sleep(1)

    session.get(
        "https://www.nseindia.com/report-detail/eq_security",
        timeout=30
    )

    time.sleep(1)

    return session
def get_symbols():

    conn = get_connection()

    sql = """
    SELECT
        u.symbol,
        u.isin,
        COALESCE(
            date_trunc('month', l.listing_date)::date,
            DATE '1996-01-01'
        ) AS listing_date
    FROM research.universe_master u
    LEFT JOIN research.symbol_listing_dates l
        ON u.symbol = l.symbol
    ORDER BY u.symbol;
    """

    df = pd.read_sql(sql, conn)

    conn.close()

    print(f"Symbols found : {len(df)}")

    return df
def build_windows(start_date):

    windows = []

    start = datetime.combine(start_date, datetime.min.time())
    today = datetime.today()

    while start <= today:

        end = start + relativedelta(months=1) - relativedelta(days=1)

        if end > today:
            end = today

        windows.append((
            start.strftime("%d-%m-%Y"),
            end.strftime("%d-%m-%Y")
        ))

        start = end + relativedelta(days=1)

    return windows

def is_completed(symbol, from_date, to_date):

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        SELECT 1
        FROM research.nse_security_history_progress
        WHERE symbol=%s
          AND from_date=%s
          AND to_date=%s
        """,
        (
            symbol,
            datetime.strptime(from_date, "%d-%m-%Y").date(),
            datetime.strptime(to_date, "%d-%m-%Y").date()
        )

    )

    done = cur.fetchone() is not None

    cur.close()
    conn.close()

    return done


def mark_completed(symbol, from_date, to_date):

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO research.nse_security_history_progress
        (
            symbol,
            from_date,
            to_date,
            completed_at
        )
        VALUES (%s, %s, %s, now())
        ON CONFLICT DO NOTHING
        """,
        (
            symbol,
            datetime.strptime(from_date, "%d-%m-%Y").date(),
            datetime.strptime(to_date, "%d-%m-%Y").date()
        )

    )

    conn.commit()

    cur.close()
    conn.close()

def fetch_window(session, symbol, from_date, to_date):

    params = {
        "from": from_date,
        "to": to_date,
        "symbol": symbol,
        "type": "priceVolumeDeliverable",
        "series": "ALL",
    }

    print(f"\nDownloading : {symbol}")
    print(f"Period      : {from_date} -> {to_date}")

    for attempt in range(3):

        try:

            r = session.get(
                BASE_URL,
                params=params,
                timeout=30
            )

            print("HTTP:", r.status_code)

            if r.status_code != 200:
                raise RuntimeError(f"HTTP {r.status_code}")

            data = r.json()

            rows = data.get("data", [])

            print("Rows downloaded :", len(rows))

            return pd.DataFrame(rows)

        except Exception as e:

            print(f"Attempt {attempt + 1}/3 failed : {e}")

            if attempt == 2:
                raise

            print("Refreshing NSE session...")

            session = get_session()

            requests_since_refresh = 0

            time.sleep(5 * (attempt + 1))

def clean_num(x):

    if pd.isna(x):
        return None

    x = str(x).replace(",", "").strip()

    if x in ("", "-", "nan", "None", "NaN"):
        return None

    try:
        return float(x)
    except Exception:
        return None

def normalize(df, symbol, isin):

    if df.empty:
        return pd.DataFrame()

    out = pd.DataFrame()

    out["symbol"] = df["CH_SYMBOL"]
    out["isin"] = isin
    out["series"] = df["CH_SERIES"]

    out["trade_date"] = pd.to_datetime(
        df["mTIMESTAMP"],
        format="%d-%b-%Y"
    ).dt.date

    out["prev_close"] = df["CH_PREVIOUS_CLS_PRICE"].apply(clean_num)

    out["open_price"] = df["CH_OPENING_PRICE"].apply(clean_num)
    out["high_price"] = df["CH_TRADE_HIGH_PRICE"].apply(clean_num)
    out["low_price"] = df["CH_TRADE_LOW_PRICE"].apply(clean_num)
    out["last_price"] = df["CH_LAST_TRADED_PRICE"].apply(clean_num)
    out["close_price"] = df["CH_CLOSING_PRICE"].apply(clean_num)

    out["vwap"] = df["VWAP"].apply(clean_num)

    out["traded_qty"] = df["CH_TOT_TRADED_QTY"].apply(clean_num)
    out["turnover"] = df["CH_TOT_TRADED_VAL"].apply(clean_num)
    out["no_of_trades"] = df["CH_TOTAL_TRADES"].apply(clean_num)

    out["deliverable_qty"] = df["COP_DELIV_QTY"].apply(clean_num)
    out["deliverable_pct"] = df["COP_DELIV_PERC"].apply(clean_num)

    if "CA" in df.columns:
        out["corporate_actions"] = df["CA"].apply(
            lambda x: Json(x if isinstance(x, list) else [])
        )
    else:
        out["corporate_actions"] = [Json([])] * len(out)

    out["source"] = "NSE_SECURITY_HISTORY_JSON"

    out["yahoo_adj_close"] = None

    out["adjustment_updated_at"] = None

    # Convert all NaN values to Python None
    out = out.where(pd.notnull(out), None)

    # Force column order to match INSERT statement
    out = out[
        [
            "symbol",
            "isin",
            "series",
            "trade_date",
            "prev_close",
            "open_price",
            "high_price",
            "low_price",
            "last_price",
            "close_price",
            "yahoo_adj_close",
            "vwap",
            "traded_qty",
            "turnover",
            "no_of_trades",
            "deliverable_qty",
            "deliverable_pct",
            "corporate_actions",
            "source",
            "adjustment_updated_at",
        ]
    ]

    print("\n", symbol)

    for c in [
        "traded_qty",
        "turnover",
        "no_of_trades",
        "deliverable_qty",
    ]:
        print(c, out[c].max())


    return out

def insert_df(df):

    if df.empty:
        return 0

    conn = get_connection()

    cur = conn.cursor()

    sql = f"""
    INSERT INTO {TABLE}
    (
        symbol,
        isin,
        series,
        trade_date,

        prev_close,

        open_price,
        high_price,
        low_price,
        last_price,
        close_price,

        yahoo_adj_close,

        vwap,

        traded_qty,
        turnover,
        no_of_trades,

        deliverable_qty,
        deliverable_pct,

        corporate_actions,

        source,
        adjustment_updated_at

    )
    VALUES %s

    ON CONFLICT (symbol, series, trade_date)
    DO NOTHING;
    """

    values = list(df.itertuples(index=False, name=None))

    execute_values(
        cur,
        sql,
        values,
        page_size=500
    )

    inserted = cur.rowcount

    conn.commit()

    cur.close()
    conn.close()

    return inserted

    conn.commit()

    inserted = cur.rowcount

    conn.commit()

    cur.close()
    conn.close()

    return inserted

def main():

    windows_completed = 0
    windows_skipped = 0

    session = get_session()

    symbols = get_symbols()

    total_rows = 0

    failed = []

    requests_since_refresh = 0

    for i, row in enumerate(symbols.itertuples(index=False), 1):

        symbol = row.symbol
        isin = row.isin
        listing_date = row.listing_date

        windows = build_windows(listing_date)

        print("\n" + "=" * 60)
        print(f"[{i}/{len(symbols)}] {symbol}")
        print("=" * 60)

        for from_date, to_date in windows:

            if is_completed(symbol, from_date, to_date):
                print(f"Skipping completed : {from_date} -> {to_date}")
                windows_skipped += 1
                continue

            try:

                raw = fetch_window(
                    session,
                    symbol,
                    from_date,
                    to_date
                )

                requests_since_refresh += 1

                if requests_since_refresh >= 40:
                    print("\nProactive NSE session refresh...\n")
                    session = get_session()
                    requests_since_refresh = 0


                if raw.empty:
                    print("No data")

                    mark_completed(
                        symbol,
                        from_date,
                        to_date
                    )

                    windows_completed += 1
                    continue

                norm = normalize(
                    raw,
                    symbol,
                    isin
                )

                inserted = insert_df(norm)

                print(f"Inserted : {inserted}")

                mark_completed(
                    symbol,
                    from_date,
                    to_date
                )

                windows_completed += 1

                total_rows += inserted

                time.sleep(REQUEST_DELAY)

            except Exception as e:

                print(e)

                failed.append({
                    "symbol": symbol,
                    "from": from_date,
                    "to": to_date,
                    "error": str(e)
                })

                continue

    if failed:

        pd.DataFrame(failed).to_csv(
            "failed_windows.csv",
            index=False
        )

        print("failed_windows.csv written")

    print("\n==========================")
    print("DOWNLOAD COMPLETE")
    print("==========================")
    print("Rows inserted      :", total_rows)
    print("Windows completed  :", windows_completed)
    print("Windows skipped    :", windows_skipped)
    print("Windows failed     :", len(failed))

if __name__ == "__main__":
    main()

