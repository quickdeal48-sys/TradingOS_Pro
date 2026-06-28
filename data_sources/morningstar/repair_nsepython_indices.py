import time
import pandas as pd
import psycopg2

from psycopg2.extras import execute_batch
from nsepythonserver import index_history

DB = {
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
    "host": "127.0.0.1",
    "port": 5433
}

REPAIR_MAP = {
    "NIFTY SERV SECTOR": "NIFTY SERV SECTOR",
    "NIFTY MIDCAP 150": "NIFTY MIDCAP 150",
    "NIFTY100 QUALTY30": "NIFTY100 QUALTY30",
    "NIFTY200 QUALTY30": "NIFTY200 QUALITY 30"
}

START_DATE = "01-01-2022"
END_DATE = "04-06-2026"


def get_conn():
    return psycopg2.connect(**DB)


def fetch_index(db_name, nse_name):

    for attempt in range(1, 6):

        try:

            print(
                f"\nFetching {db_name} "
                f"(attempt {attempt}/5)"
            )

            df = index_history(
                nse_name,
                START_DATE,
                END_DATE
            )

            if df is None or df.empty:
                print("Empty dataframe")
                time.sleep(5)
                continue

            print(
                f"Retrieved {len(df)} rows "
                f"for {db_name}"
            )

            df["trade_date"] = pd.to_datetime(
                df["HistoricalDate"],
                format="%d %b %Y"
            ).dt.date

            df["index_name"] = db_name

            df = df.rename(
                columns={
                    "OPEN": "open",
                    "HIGH": "high",
                    "LOW": "low",
                    "CLOSE": "close"
                }
            )

            return df[
                [
                    "trade_date",
                    "index_name",
                    "open",
                    "high",
                    "low",
                    "close"
                ]
            ]

        except Exception as e:

            print(
                f"{db_name} "
                f"attempt {attempt} failed:"
            )

            print(e)

            time.sleep(5)

    return None


def insert_index(df):

    conn = get_conn()
    cur = conn.cursor()

    rows = [
        (
            r.trade_date,
            r.index_name,
            float(r.open),
            float(r.high),
            float(r.low),
            float(r.close)
        )
        for r in df.itertuples()
    ]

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

    execute_batch(
        cur,
        sql,
        rows,
        page_size=1000
    )

    conn.commit()

    cur.close()
    conn.close()

    print(
        f"Inserted {len(rows)} rows"
    )


def main():

    total = 0

    for db_name, nse_name in REPAIR_MAP.items():

        try:

            df = fetch_index(
                db_name,
                nse_name
            )

            if df is None:
                print(
                    f"Skipping {db_name}"
                )
                continue

            insert_index(df)

            total += len(df)

            print(
                "Sleeping 2 seconds..."
            )

            time.sleep(2)

        except Exception as e:

            print(
                f"ERROR {db_name}: {e}"
            )

            time.sleep(5)

    print("\n===================")
    print(f"TOTAL ROWS: {total}")
    print("===================\n")


if __name__ == "__main__":
    main()

