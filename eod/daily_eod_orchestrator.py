
# -*- coding: utf-8 -*-

import os
import sys
import argparse
import subprocess
import traceback
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import requests
import psycopg2


IST = ZoneInfo("Asia/Kolkata")

PROJECT_ROOT = "/mnt/e/Trading/TradingOS_Pro"
EOD_DIR = os.path.join(PROJECT_ROOT, "eod")
ARCHIVE_ROOT = os.path.join(PROJECT_ROOT, "Samco_Extracted", "csv")

DB_DSN = os.getenv(
    "DB_DSN",
    "dbname=trading user=postgres host=127.0.0.1 port=5433"
)

PGPASSWORD = os.getenv("PGPASSWORD", "StrongPass123")
TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")

RAW_TABLES = [
    "public.nse_cash_eod",
    "public.bse_cash_eod",
    "public.nse_fo_eod",
]

DERIVED_TABLES = [
    "public.eq_daily",
    "public.eq_eod",
    "public.ohlc_eod",
    "public.ohlc_1d_nse",
    "public.equity_adjusted_daily",
    "public.eod_vwap_delivery",
]

OPTIONAL_TABLES = [
    "public.mcx_eod",
]


def now_ist():
    return datetime.now(IST)


def today_ist():
    return now_ist().date()


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def is_weekend(d):
    return d.weekday() >= 5


def business_days(start, end):
    cur = start
    while cur <= end:
        if not is_weekend(cur):
            yield cur
        cur += timedelta(days=1)


def send_telegram(message):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return

    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={
                "chat_id": TELEGRAM_CHAT_ID,
                "text": message,
            },
            timeout=10,
        )
    except Exception:
        pass


def connect():
    return psycopg2.connect(DB_DSN)


def scalar(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone()[0]


def exec_sql(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params or ())
    conn.commit()


def audit(conn, source_table, trading_day, status):
    exec_sql(
        conn,
        """
        INSERT INTO data_ops.eod_gap_audit
        (run_ts, source_table, symbol, trading_day, status)
        VALUES (NOW(), %s, NULL, %s, %s)
        """,
        (source_table, trading_day, status),
    )


def max_trade_date(conn, table_name):
    if table_name == "public.eq_eod":
        return scalar(conn, "SELECT MAX(ts::date) FROM public.eq_eod")

    if table_name == "public.ohlc_1d_nse":
        return scalar(conn, "SELECT MAX(ts) FROM public.ohlc_1d_nse")

    if table_name == "public.ohlc_eod":
        return scalar(conn, "SELECT MAX(date) FROM public.ohlc_eod")

    return scalar(conn, f"SELECT MAX(trade_date) FROM {table_name}")


def count_for_day(conn, table_name, d):
    if table_name == "public.eq_eod":
        return scalar(conn, "SELECT COUNT(*) FROM public.eq_eod WHERE ts::date=%s", (d,))

    if table_name == "public.ohlc_1d_nse":
        return scalar(conn, "SELECT COUNT(*) FROM public.ohlc_1d_nse WHERE ts=%s", (d,))

    if table_name == "public.ohlc_eod":
        return scalar(conn, "SELECT COUNT(*) FROM public.ohlc_eod WHERE date=%s", (d,))

    return scalar(conn, f"SELECT COUNT(*) FROM {table_name} WHERE trade_date=%s", (d,))


def get_latest_core_date(conn):
    dates = []

    for table_name in RAW_TABLES + DERIVED_TABLES:
        try:
            d = max_trade_date(conn, table_name)
            if d is not None:
                dates.append(d)
        except Exception:
            conn.rollback()

    if not dates:
        return None

    return min(dates)


def expected_end_date():
    today = today_ist()

    if today.weekday() == 5:
        return today - timedelta(days=1)

    if today.weekday() == 6:
        return today - timedelta(days=2)

    return today


def detect_missing_days(conn, from_date=None, to_date=None):
    if to_date is None:
        to_date = expected_end_date()

    if from_date is None:
        latest = get_latest_core_date(conn)
        if latest is None:
            raise RuntimeError("Could not detect latest core EOD date")
        from_date = latest + timedelta(days=1)

    days = list(business_days(from_date, to_date))
    missing = []

    for d in days:
        nse_count = count_for_day(conn, "public.nse_cash_eod", d)
        bse_count = count_for_day(conn, "public.bse_cash_eod", d)
        fo_count = count_for_day(conn, "public.nse_fo_eod", d)
        eq_count = count_for_day(conn, "public.eq_daily", d)
        ohlc_count = count_for_day(conn, "public.ohlc_1d_nse", d)

        if (
            nse_count == 0
            or bse_count == 0
            or fo_count == 0
            or eq_count == 0
            or ohlc_count == 0
        ):
            missing.append(d)

    return missing


def summarize_dates(dates):
    if not dates:
        return "none"

    return f"{dates[0]} -> {dates[-1]} ({len(dates)} days)"


def run_cmd(cmd, env=None):
    merged_env = os.environ.copy()
    merged_env["PGPASSWORD"] = PGPASSWORD

    if env:
        merged_env.update(env)

    print("\n🚀 RUN:", " ".join(cmd))

    result = subprocess.run(
        cmd,
        cwd=PROJECT_ROOT,
        env=merged_env,
        capture_output=True,
        text=True,
    )

    if result.stdout:
        print(result.stdout)

    if result.stderr:
        print(result.stderr)

    if result.returncode != 0:
        raise RuntimeError(
            f"Command failed ({result.returncode}): {' '.join(cmd)}"
        )


def run_downloader(start_date, end_date):
    cmd = [
        sys.executable,
        os.path.join(EOD_DIR, "official_eod_downloader.py"),
        "--from-date",
        start_date.isoformat(),
        "--to-date",
        end_date.isoformat(),
    ]
    run_cmd(cmd)


def run_loader():
    cmd = [
        sys.executable,
        os.path.join(EOD_DIR, "load_official_udiff.py"),
        "--base-dir",
        ARCHIVE_ROOT,
    ]
    run_cmd(cmd)


def run_pipeline(start_date, end_date):
    cmd = [
        sys.executable,
        os.path.join(EOD_DIR, "eod_master_pipeline.py"),
        "--from-date",
        start_date.isoformat(),
        "--to-date",
        end_date.isoformat(),
    ]
    run_cmd(cmd)


def validate_day(conn, d):
    results = {}

    for table_name in RAW_TABLES + DERIVED_TABLES:
        try:
            cnt = count_for_day(conn, table_name, d)
        except Exception:
            conn.rollback()
            cnt = -1

        results[table_name] = cnt

    return results


def validate_range(conn, days):
    failures = []

    for d in days:
        stats = validate_day(conn, d)

        critical_fail = any(
            stats[t] <= 0
            for t in [
                "public.nse_cash_eod",
                "public.bse_cash_eod",
                "public.nse_fo_eod",
                "public.eq_daily",
                "public.ohlc_1d_nse",
                "public.eod_vwap_delivery",
            ]
        )

        if critical_fail:
            failures.append((d, stats))

    return failures

def orchestrate(from_date=None, to_date=None, force=False):
    conn = connect()

    try:
        missing = detect_missing_days(
            conn,
            from_date=from_date,
            to_date=to_date,
        )

        if not missing and not force:
            msg = "✅ EOD orchestrator: no missing business days."
            print(msg)
            send_telegram(msg)
            return

        if force and from_date and to_date:
            missing = list(business_days(from_date, to_date))

        print(f"📅 Missing days detected: {summarize_dates(missing)}")

        start = missing[0]
        end = missing[-1]

        send_telegram(
            f"🚀 EOD run started\n"
            f"Days: {start} → {end}"
        )

        run_downloader(start, end)
        run_loader()
        run_pipeline(start, end)

        conn.close()
        conn = connect()

        failures = validate_range(conn, missing)

        if failures:
            for d, _ in failures:
                audit(conn, "daily_eod_orchestrator", d, "FAILED")

            msg = (
                f"❌ EOD validation failures: "
                f"{len(failures)} day(s)"
            )
            print(msg)
            send_telegram(msg)
            return

        for d in missing:
            audit(conn, "daily_eod_orchestrator", d, "SUCCESS")

        msg = (
            f"✅ EOD completed successfully\n"
            f"Days: {start} → {end}"
        )

        print(msg)
        send_telegram(msg)

    except Exception as e:
        try:
            conn.rollback()
        except Exception:
            pass

        err = traceback.format_exc()

        print(err)

        send_telegram(
            f"❌ EOD orchestrator failed\n{str(e)}"
        )

        raise

    finally:
        try:
            conn.close()
        except Exception:
            pass


def parse_args():
    p = argparse.ArgumentParser()

    p.add_argument("--from-date")
    p.add_argument("--to-date")
    p.add_argument(
        "--force",
        action="store_true",
    )

    return p.parse_args()


def main():
    args = parse_args()

    from_date = parse_date(args.from_date) if args.from_date else None
    to_date = parse_date(args.to_date) if args.to_date else None

    orchestrate(
        from_date=from_date,
        to_date=to_date,
        force=args.force,
    )


if __name__ == "__main__":
    main()

