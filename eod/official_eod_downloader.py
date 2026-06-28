# -*- coding: utf-8 -*-

import os
import argparse
import zipfile
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests

IST = ZoneInfo("Asia/Kolkata")

ARCHIVE_ROOT = "/mnt/e/Trading/TradingOS_Pro/Samco_Extracted/csv"

NSE_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/all-reports",
}

BSE_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "*/*",
    "Referer": "https://www.bseindia.com/",
}

MCX_HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "*/*",
    "Referer": "https://www.mcxindia.com/market-data/bhavcopy",
}


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def yyyymmdd(d):
    return d.strftime("%Y%m%d")


def ddmmmyyyy(d):
    return d.strftime("%d%b%Y").upper()


def is_weekend(d):
    return d.weekday() >= 5


def archive_dir(start, end):
    p = os.path.join(
        ARCHIVE_ROOT,
        f"{start.isoformat()}-{end.isoformat()}"
    )
    os.makedirs(p, exist_ok=True)
    return p


def download_file(url, out_path, headers=None, session=None):
    sess = session or requests.Session()

    try:
        r = sess.get(url, headers=headers or {}, timeout=30)
        if r.status_code == 200 and len(r.content) > 100:
            with open(out_path, "wb") as f:
                f.write(r.content)
            return True, f"OK {len(r.content)} bytes"
        return False, f"HTTP {r.status_code} size={len(r.content)}"
    except Exception as e:
        return False, f"ERR {e}"


def unzip_if_zip(path, dest_dir):
    if not path.lower().endswith(".zip"):
        return []

    extracted = []

    try:
        with zipfile.ZipFile(path, "r") as z:
            for name in z.namelist():
                z.extract(name, dest_dir)
                extracted.append(os.path.join(dest_dir, name))
    except Exception as e:
        print(f"⚠️ unzip failed {path}: {e}")

    return extracted


def nse_session():
    s = requests.Session()
    try:
        s.get("https://www.nseindia.com", headers=NSE_HEADERS, timeout=15)
    except Exception:
        pass
    return s


def candidate_urls(d):
    ymd = yyyymmdd(d)
    ddm = ddmmmyyyy(d)

    urls = {
        "NSE_CM_UDIFF": [
            f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.csv.zip",
            f"https://nsearchives.nseindia.com/content/cm/BhavCopy_NSE_CM_0_0_0_{ymd}_F_0000.zip",
        ],
        "NSE_FO_UDIFF": [
            f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{ymd}_F_0000.csv.zip",
            f"https://nsearchives.nseindia.com/content/fo/BhavCopy_NSE_FO_0_0_0_{ymd}_F_0000.zip",
            f"https://nsearchives.nseindia.com/content/historical/DERIVATIVES/{d.year}/{d.strftime('%b').upper()}/fo{ddm}bhav.csv.zip",
        ],
        "BSE_UDIFF": [
            f"https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{ymd}_F_0000.csv",
            f"https://www.bseindia.com/download/BhavCopy/Equity/BhavCopy_BSE_CM_0_0_0_{ymd}_F_0000.csv.zip",
            f"https://www.bseindia.com/download/BhavCopy/Equity/EQ{d.strftime('%d%m%y')}_CSV.ZIP",
        ],
        "MCX_BHAV": [
            f"https://www.mcxindia.com/docs/default-source/market-data/bhavcopy/{ymd}.csv",
            f"https://www.mcxindia.com/docs/default-source/market-data/bhavcopy/bhavcopy_{ymd}.csv",
            f"https://www.mcxindia.com/docs/default-source/market-data/bhavcopy/BhavCopy_{ymd}.csv",
        ],
    }

    return urls


def download_day(d, out_dir):
    if is_weekend(d):
        print(f"⏭️ weekend skip {d}")
        return

    print(f"\n📅 Downloading official EOD files for {d}")

    urls = candidate_urls(d)
    sess = nse_session()

    for label, candidates in urls.items():
        success = False

        for idx, url in enumerate(candidates, start=1):
            ext = ".zip" if ".zip" in url.lower() else ".csv"
            out_file = os.path.join(
                out_dir,
                f"{yyyymmdd(d)}_{label}_{idx}{ext}"
            )

            if label.startswith("NSE"):
                headers = NSE_HEADERS
                session = sess
            elif label.startswith("BSE"):
                headers = BSE_HEADERS
                session = None
            else:
                headers = MCX_HEADERS
                session = None

            ok, msg = download_file(url, out_file, headers=headers, session=session)

            if ok:
                print(f"✅ {label}: {url}")
                print(f"   saved: {out_file}")
                unzip_if_zip(out_file, out_dir)
                success = True
                break

            print(f"❌ {label} candidate {idx}: {msg}")

        if not success:
            print(f"⚠️ {label}: all candidates failed for {d}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--from-date", required=True)
    p.add_argument("--to-date", required=True)
    args = p.parse_args()

    start = parse_date(args.from_date)
    end = parse_date(args.to_date)

    out_dir = archive_dir(start, end)

    d = start
    while d <= end:
        download_day(d, out_dir)
        d += timedelta(days=1)

    print(f"\n✅ Download attempt complete: {out_dir}")


if __name__ == "__main__":
    main()
