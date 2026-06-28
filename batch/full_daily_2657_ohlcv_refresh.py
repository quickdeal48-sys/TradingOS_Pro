# -*- coding: utf-8 -*-
# =========================================================
# TradingOS_Pro — Full Daily 2657 OHLCV Refresh V2
#
# Purpose:
#   After market close, fetch 1-minute OHLCV from Upstox
#   historical API for full NSE cash universe.
#
# Key V2 fixes:
#   - Rate-limit safe
#   - 429 Cloudflare backoff
#   - low worker count default
#   - cooldown after every batch
#   - better failure reporting
#   - ETF/fund filter
#   - graceful stop before 03:20 IST
#   - ON CONFLICT DO NOTHING
#
# Run:
#   PYTHONPATH=. python batch/full_daily_2657_ohlcv_refresh.py --date 2026-05-22 --workers 2
# =========================================================

import os
import json
import time
import argparse
import requests
import psycopg2
from pathlib import Path
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import quote
from concurrent.futures import ThreadPoolExecutor, as_completed
from psycopg2.extras import execute_values

import pandas as pd


# =========================================================
# CONFIG
# =========================================================

IST = ZoneInfo("Asia/Kolkata")

PROJECT_ROOT = Path("/mnt/e/Trading/TradingOS_Pro")
UNIVERSE_CSV = Path("/mnt/e/Trading/Config/nse_cash_equity_only.csv")
TOKEN_PATH = Path("/mnt/d/Trading/UpstoxToken/token.json")

SCHEMA = "trading_os_pro"
TABLE = "ohlc_1m"

STOP_TIME_IST = "03:20"

DEFAULT_WORKERS = 2
REQUEST_TIMEOUT = 30

MAX_RETRIES = 5
BASE_BACKOFF_SECONDS = 5
RATE_LIMIT_BACKOFF_SECONDS = 90

BATCH_SIZE = 100
BATCH_COOLDOWN_SECONDS = 45

PER_REQUEST_SLEEP = 0.20

DB_CONFIG = {
    "host": "127.0.0.1",
    "port": 5433,
    "database": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


# =========================================================
# TIME HELPERS
# =========================================================

def now_ist():
    return datetime.now(IST)


def compute_stop_dt():
    now = now_ist()
    h, m = map(int, STOP_TIME_IST.split(":"))
    stop = now.replace(hour=h, minute=m, second=0, microsecond=0)

    if now >= stop:
        stop += timedelta(days=1)

    return stop


def is_weekend(d: date):
    return d.weekday() >= 5


def is_market_candle(ts):
    t = ts.time()
    return (
        datetime.strptime("09:15", "%H:%M").time()
        <= t
        <= datetime.strptime("15:30", "%H:%M").time()
    )


# =========================================================
# DB / TOKEN
# =========================================================

def get_conn():
    conn = psycopg2.connect(**DB_CONFIG)
    conn.autocommit = False
    return conn


def safe_db_connect(retries=10):
    for i in range(retries):
        try:
            return get_conn()
        except psycopg2.OperationalError:
            print(f"⚠️ DB not ready, retry {i + 1}/{retries}")
            time.sleep(5)

    raise RuntimeError("❌ Database not reachable")


def load_token():
    with open(TOKEN_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)

    token = data.get("access_token") or data.get("accessToken") or data.get("token")

    if not token:
        raise RuntimeError(f"No access token found in {TOKEN_PATH}")

    return token


def setup_db():
    conn = safe_db_connect()
    cur = conn.cursor()

    cur.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA};")

    cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {SCHEMA}.{TABLE} (
            instrument_key TEXT NOT NULL,
            ts TIMESTAMP NOT NULL,
            open NUMERIC,
            high NUMERIC,
            low NUMERIC,
            close NUMERIC,
            volume NUMERIC,
            PRIMARY KEY (instrument_key, ts)
        );
    """)

    conn.commit()
    cur.close()
    conn.close()


# =========================================================
# UNIVERSE
# =========================================================

def looks_like_fund_or_etf(instrument_key, symbol):
    ik = str(instrument_key).upper()
    sym = str(symbol).upper()

    # Common non-equity ISIN prefix used by mutual fund / ETF units.
    if "|INF" in ik:
        return True

    bad_keywords = [
        "ETF",
        "BEES",
        "NIFTY",
        "MIDCAPETF",
        "LIQUID",
        "GOLD",
        "SILVER",
        "BANKETF",
        "PSUBNK",
        "CONSUMBEES",
    ]

    if any(x in sym for x in bad_keywords):
        return True

    return False


def load_universe():
    df = pd.read_csv(UNIVERSE_CSV)
    df.columns = [c.strip().lower() for c in df.columns]

    if "instrument_key" not in df.columns:
        raise RuntimeError(f"instrument_key column missing in {UNIVERSE_CSV}. Columns={list(df.columns)}")

    symbol_col = None
    for c in ["trading_symbol", "symbol", "tradingsymbol"]:
        if c in df.columns:
            symbol_col = c
            break

    if symbol_col is None:
        df["symbol"] = df["instrument_key"]
        symbol_col = "symbol"

    df["instrument_key"] = df["instrument_key"].astype(str).str.strip()
    df[symbol_col] = df[symbol_col].astype(str).str.strip()

    df = df[df["instrument_key"].str.startswith("NSE_EQ|")]
    df = df.drop_duplicates(subset=["instrument_key"])

    before = len(df)

    df = df[
        ~df.apply(
            lambda r: looks_like_fund_or_etf(r["instrument_key"], r[symbol_col]),
            axis=1,
        )
    ].copy()

    after = len(df)

    rows = list(zip(df["instrument_key"], df[symbol_col]))

    print(f"✅ Universe loaded: {before} NSE_EQ rows")
    print(f"✅ After ETF/Fund filter: {after} rows")
    print(f"🧹 Excluded: {before - after}")

    if not rows:
        raise RuntimeError("No valid NSE_EQ instruments found")

    return rows


# =========================================================
# API FETCH
# =========================================================

def build_url(instrument_key, target_date):
    return (
        "https://api.upstox.com/v3/historical-candle/"
        f"{quote(instrument_key)}/minutes/1/"
        f"{target_date}/{target_date}"
    )


def parse_candles(instrument_key, candles):
    rows = []

    for c in candles:
        try:
            ts = datetime.fromisoformat(c[0]).astimezone(IST).replace(tzinfo=None)

            if not is_market_candle(ts):
                continue

            rows.append((
                instrument_key,
                ts,
                float(c[1]),
                float(c[2]),
                float(c[3]),
                float(c[4]),
                float(c[5]) if len(c) > 5 and c[5] is not None else 0.0,
            ))

        except Exception:
            continue

    return rows


def fetch_one_day(instrument_key, symbol, target_date, headers, stop_dt):
    url = build_url(instrument_key, target_date)

    attempt = 0

    while attempt <= MAX_RETRIES:
        if now_ist() >= stop_dt:
            return {
                "instrument_key": instrument_key,
                "symbol": symbol,
                "ok": False,
                "status": "STOP_TIME",
                "rows": [],
                "error": "Stop time reached",
            }

        attempt += 1

        try:
            r = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT)

            if r.status_code == 200:
                payload = r.json()
                candles = payload.get("data", {}).get("candles", [])

                rows = parse_candles(instrument_key, candles)

                return {
                    "instrument_key": instrument_key,
                    "symbol": symbol,
                    "ok": True,
                    "status": 200,
                    "rows": rows,
                    "error": None,
                    "attempts": attempt,
                }

            if r.status_code == 400:
                # Could be genuine no data OR endpoint limitation.
                return {
                    "instrument_key": instrument_key,
                    "symbol": symbol,
                    "ok": False,
                    "status": 400,
                    "rows": [],
                    "error": "NO_DATA_400",
                    "attempts": attempt,
                }

            if r.status_code == 401:
                return {
                    "instrument_key": instrument_key,
                    "symbol": symbol,
                    "ok": False,
                    "status": 401,
                    "rows": [],
                    "error": "TOKEN_UNAUTHORIZED",
                    "attempts": attempt,
                }

            if r.status_code == 429:
                sleep_s = RATE_LIMIT_BACKOFF_SECONDS + (attempt * BASE_BACKOFF_SECONDS)
                print(f"🚦 429 rate limit for {symbol} | sleeping {sleep_s}s | attempt {attempt}/{MAX_RETRIES}")
                time.sleep(sleep_s)
                continue

            if 500 <= r.status_code <= 599:
                sleep_s = BASE_BACKOFF_SECONDS * attempt
                print(f"⚠️ Server {r.status_code} for {symbol} | sleeping {sleep_s}s")
                time.sleep(sleep_s)
                continue

            return {
                "instrument_key": instrument_key,
                "symbol": symbol,
                "ok": False,
                "status": r.status_code,
                "rows": [],
                "error": r.text[:500],
                "attempts": attempt,
            }

        except requests.exceptions.Timeout:
            sleep_s = BASE_BACKOFF_SECONDS * attempt
            print(f"⏱ Timeout {symbol} | sleeping {sleep_s}s")
            time.sleep(sleep_s)
            continue

        except Exception as e:
            sleep_s = BASE_BACKOFF_SECONDS * attempt
            if attempt <= MAX_RETRIES:
                time.sleep(sleep_s)
                continue

            return {
                "instrument_key": instrument_key,
                "symbol": symbol,
                "ok": False,
                "status": None,
                "rows": [],
                "error": str(e),
                "attempts": attempt,
            }

    return {
        "instrument_key": instrument_key,
        "symbol": symbol,
        "ok": False,
        "status": "RETRY_EXHAUSTED",
        "rows": [],
        "error": "Retry exhausted",
        "attempts": attempt,
    }


# =========================================================
# INSERT
# =========================================================

def insert_rows(conn, rows):
    if not rows:
        return 0

    cur = conn.cursor()

    execute_values(
        cur,
        f"""
        INSERT INTO {SCHEMA}.{TABLE}
            (instrument_key, ts, open, high, low, close, volume)
        VALUES %s
        ON CONFLICT (instrument_key, ts) DO NOTHING
        """,
        rows,
        page_size=1000,
    )

    inserted = cur.rowcount if cur.rowcount is not None else 0

    conn.commit()
    cur.close()

    return inserted


# =========================================================
# MAIN REFRESH
# =========================================================

def process_batch(batch, target_date, headers, stop_dt, workers, conn):
    done = 0
    ok_count = 0
    fail_count = 0
    candles = 0
    inserted_total = 0
    failures = []

    with ThreadPoolExecutor(max_workers=workers) as executor:
        futures = {
            executor.submit(
                fetch_one_day,
                instrument_key,
                symbol,
                target_date,
                headers,
                stop_dt,
            ): (instrument_key, symbol)
            for instrument_key, symbol in batch
        }

        for fut in as_completed(futures):
            result = fut.result()
            done += 1

            if result["ok"]:
                ok_count += 1
                rows = result["rows"]
                candles += len(rows)

                try:
                    inserted = insert_rows(conn, rows)
                    inserted_total += inserted

                except psycopg2.OperationalError:
                    print("⚠️ DB reconnect during insert")
                    conn.close()
                    conn = safe_db_connect()
                    inserted = insert_rows(conn, rows)
                    inserted_total += inserted

            else:
                fail_count += 1
                failures.append({
                    "instrument_key": result["instrument_key"],
                    "symbol": result["symbol"],
                    "status": result["status"],
                    "error": result["error"],
                    "attempts": result.get("attempts"),
                })

            time.sleep(PER_REQUEST_SLEEP)

    return {
        "done": done,
        "ok": ok_count,
        "fail": fail_count,
        "candles": candles,
        "inserted": inserted_total,
        "failures": failures,
        "conn": conn,
    }


def run_refresh(target_date, workers):
    if is_weekend(target_date):
        print(f"⏸ {target_date} is weekend. No refresh needed.")
        return

    stop_dt = compute_stop_dt()

    print("🚀 FULL DAILY 2657 OHLCV REFRESH V2")
    print(f"📅 Target date : {target_date}")
    print(f"🧵 Workers     : {workers}")
    print(f"📦 Batch size  : {BATCH_SIZE}")
    print(f"🧊 Cooldown    : {BATCH_COOLDOWN_SECONDS}s")
    print(f"🛑 Stop time   : {stop_dt.strftime('%Y-%m-%d %H:%M:%S IST')}")
    print(f"📁 Universe    : {UNIVERSE_CSV}")
    print(f"🗄 DB table    : {SCHEMA}.{TABLE}")

    setup_db()

    token = load_token()

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    universe = load_universe()
    total = len(universe)

    conn = safe_db_connect()

    total_done = 0
    total_ok = 0
    total_fail = 0
    total_candles = 0
    total_inserted = 0
    all_failures = []

    try:
        for start in range(0, total, BATCH_SIZE):
            if now_ist() >= stop_dt:
                print("🛑 Stop time reached before next batch")
                break

            batch = universe[start:start + BATCH_SIZE]
            batch_no = start // BATCH_SIZE + 1
            total_batches = (total + BATCH_SIZE - 1) // BATCH_SIZE

            print("=" * 80)
            print(f"📦 Batch {batch_no}/{total_batches} | symbols {start + 1}-{start + len(batch)}")
            print("=" * 80)

            result = process_batch(
                batch=batch,
                target_date=target_date,
                headers=headers,
                stop_dt=stop_dt,
                workers=workers,
                conn=conn,
            )

            conn = result["conn"]

            total_done += result["done"]
            total_ok += result["ok"]
            total_fail += result["fail"]
            total_candles += result["candles"]
            total_inserted += result["inserted"]
            all_failures.extend(result["failures"])

            print(
                f"📊 TOTAL Progress {total_done}/{total} | "
                f"OK={total_ok} FAIL={total_fail} "
                f"candles={total_candles} inserted={total_inserted}"
            )

            if now_ist() >= stop_dt:
                print("🛑 Stop time reached after batch")
                break

            if batch_no < total_batches:
                print(f"🧊 Cooldown {BATCH_COOLDOWN_SECONDS}s before next batch...")
                time.sleep(BATCH_COOLDOWN_SECONDS)

    finally:
        conn.close()

    report_dir = PROJECT_ROOT / "system_memory"
    report_dir.mkdir(exist_ok=True)

    report_path = report_dir / f"DAILY_2657_OHLCV_REFRESH_V2_{target_date}.json"

    with open(report_path, "w", encoding="utf-8") as f:
        json.dump({
            "version": "V2",
            "target_date": str(target_date),
            "workers": workers,
            "batch_size": BATCH_SIZE,
            "cooldown_seconds": BATCH_COOLDOWN_SECONDS,
            "total_universe": total,
            "done": total_done,
            "ok": total_ok,
            "failed": total_fail,
            "candles_fetched": total_candles,
            "rows_inserted": total_inserted,
            "failures": all_failures[:2000],
            "generated_at": now_ist().strftime("%Y-%m-%d %H:%M:%S IST"),
        }, f, indent=2)

    print("✅ Refresh complete V2")
    print(f"📊 Done={total_done}/{total}")
    print(f"✅ OK={total_ok}")
    print(f"❌ Failed={total_fail}")
    print(f"🕯 Candles fetched={total_candles}")
    print(f"🧾 Rows inserted={total_inserted}")
    print(f"📄 Report={report_path}")


def main():
    ap = argparse.ArgumentParser()

    ap.add_argument(
        "--date",
        default=None,
        help="Target date YYYY-MM-DD. Default=today IST.",
    )

    ap.add_argument(
        "--workers",
        type=int,
        default=DEFAULT_WORKERS,
        help="Concurrent API workers. Default=2.",
    )

    args = ap.parse_args()

    target_date = (
        datetime.strptime(args.date, "%Y-%m-%d").date()
        if args.date
        else now_ist().date()
    )

    run_refresh(target_date, args.workers)


if __name__ == "__main__":
    main()
