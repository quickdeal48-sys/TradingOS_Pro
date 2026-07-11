import json
import time
import psycopg2

from psycopg2.extras import Json
from datetime import datetime

from nse_client import NSEClient


DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/149.0.0.0 Safari/537.36",
    "Accept": "*/*",
    "Accept-Language": "en-GB,en;q=0.9",
    "Referer": "https://www.nseindia.com/all-reports",
    "X-Requested-With": "XMLHttpRequest",
}


def get_connection():
    return psycopg2.connect(**DB)


client = None


def fetch_json(url, params=None):

    global client

    if client is None:
        client = NSEClient()

    r = client.get(
        url,
        params=params
    )

    print("URL:", r.url)
    print("HTTP:", r.status_code)

    return r.json()


def insert_report_links(report_date, report_group, rows):
    if not rows:
        return 0

    conn = get_connection()
    cur = conn.cursor()

    inserted = 0

    for row in rows:
        report_name = row.get("name")
        report_type = row.get("type")
        category = row.get("category")
        section = row.get("section")
        link = row.get("link")

        if not link:
            continue

        cur.execute(
            """
            INSERT INTO research.nse_report_links
            (
                report_date,
                report_group,
                report_name,
                report_type,
                category,
                section,
                link,
                raw_json
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING
            """,
            (
                report_date,
                report_group,
                report_name,
                report_type,
                category,
                section,
                link,
                Json(row),
            )
        )

        inserted += cur.rowcount

    conn.commit()
    cur.close()
    conn.close()

    return inserted


def fetch_merged_daily_reports(key, report_date):
    url = "https://www.nseindia.com/api/merged-daily-reports"

    data = fetch_json(
        url,
        params={"key": key}
    )

    print(f"\nMerged daily reports: {key}")
    print("Rows:", len(data))

    for row in data:
        print(row.get("name"), "=>", row.get("link"))

    inserted = insert_report_links(
        report_date=report_date,
        report_group=key,
        rows=data
    )

    print("Inserted:", inserted)


def main():

    # Change this date later if required.
    report_date = datetime.today().date()

    fetch_merged_daily_reports(
        key="favDerivatives",
        report_date=report_date
    )


if __name__ == "__main__":
    main()

