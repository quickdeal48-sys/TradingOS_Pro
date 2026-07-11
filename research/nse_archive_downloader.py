import os
import time
import hashlib
from pathlib import Path
from urllib.parse import urlparse

import psycopg2
import requests


DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/149.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-GB,en;q=0.9",
    "Referer": "https://www.nseindia.com/all-reports",
    "X-Requested-With": "XMLHttpRequest",
}


ARCHIVE_ROOT = Path("/mnt/e/Trading_Data/NSE_Archives")


REQUEST_DELAY = 1.0


def get_connection():
    return psycopg2.connect(**DB)


def get_session():

    session = requests.Session()

    session.headers.update(HEADERS)

    print("Connecting to NSE...")

    session.get(
        "https://www.nseindia.com/",
        timeout=30
    )

    time.sleep(1)

    session.get(
        "https://www.nseindia.com/all-reports",
        timeout=30
    )

    time.sleep(1)

    return session


def md5sum(filename):

    h = hashlib.md5()

    with open(filename, "rb") as f:

        for chunk in iter(lambda: f.read(1024 * 1024), b""):

            h.update(chunk)

    return h.hexdigest()
def get_pending_reports():

    conn = get_connection()

    cur = conn.cursor()

    cur.execute(
        """
        SELECT
            report_date,
            report_group,
            report_name,
            link
        FROM research.nse_report_links
        WHERE NOT EXISTS
        (
            SELECT 1
            FROM research.nse_archive_inventory i
            WHERE i.report_date = nse_report_links.report_date
              AND i.filename =
                  split_part(
                      nse_report_links.link,
                      '/',
                      array_length(
                          string_to_array(
                              nse_report_links.link,
                              '/'
                          ),
                          1
                      )
                  )
        )
        ORDER BY report_date, report_name;
        """
    )

    rows = cur.fetchall()

    cur.close()

    conn.close()

    return rows


def register_download(
    report_date,
    report_group,
    report_name,
    filename,
    local_path,
    file_size,
    md5
):

    conn = get_connection()

    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO research.nse_archive_inventory
        (
            report_date,
            report_group,
            report_name,
            filename,
            local_path,
            file_size,
            md5,
            downloaded_at,
            status
        )
        VALUES
        (
            %s,%s,%s,%s,%s,%s,%s,
            now(),
            'DOWNLOADED'
        )
        ON CONFLICT
        (
            report_date,
            filename
        )
        DO NOTHING;
        """,
        (
            report_date,
            report_group,
            report_name,
            filename,
            local_path,
            file_size,
            md5
        )
    )

    conn.commit()

    cur.close()

    conn.close()
def download_file(session, report):

    report_date, report_group, report_name, link = report

    filename = os.path.basename(urlparse(link).path)

    day_dir = (
        ARCHIVE_ROOT
        / f"{report_date.year:04d}"
        / f"{report_date.month:02d}"
        / f"{report_date.day:02d}"
    )

    day_dir.mkdir(parents=True, exist_ok=True)

    outfile = day_dir / filename

    print("\n----------------------------------------")
    print(report_name)
    print(filename)

    if outfile.exists():
        print("Already exists on disk.")
        return "SKIPPED"

    for attempt in range(3):

        try:

            r = session.get(link, timeout=120, stream=True)

            print("HTTP:", r.status_code)

            r.raise_for_status()

            with open(outfile, "wb") as f:

                for chunk in r.iter_content(1024 * 1024):

                    if chunk:
                        f.write(chunk)

            size = outfile.stat().st_size

            checksum = md5sum(outfile)

            register_download(
                report_date,
                report_group,
                report_name,
                filename,
                str(outfile),
                size,
                checksum
            )

            print(f"Downloaded : {size:,} bytes")

            time.sleep(REQUEST_DELAY)

            return "DOWNLOADED"

        except Exception as e:

            print(f"Attempt {attempt+1}/3 failed :", e)

            if outfile.exists():
                outfile.unlink()

            if attempt == 2:
                print("FAILED")
                return "FAILED"

            print("Refreshing NSE session...")

            session = get_session()

            time.sleep(5 * (attempt + 1))


def main():

    session = get_session()

    reports = get_pending_reports()

    downloaded = 0
    skipped = 0
    failed = 0

    print(f"\nPending reports : {len(reports)}")

    for report in reports:

        status = download_file(session, report)

        if status == "DOWNLOADED":
            downloaded += 1

        elif status == "SKIPPED":
            skipped += 1

        elif status == "FAILED":
            failed += 1

    print("\n==========================")
    print("DOWNLOAD COMPLETE")
    print("==========================")
    print(f"Downloaded : {downloaded}")
    print(f"Skipped    : {skipped}")
    print(f"Failed     : {failed}")


if __name__ == "__main__":

    main()

