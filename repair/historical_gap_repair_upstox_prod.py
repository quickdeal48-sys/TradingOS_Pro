# -*- coding: utf-8 -*-
"""
TradingOS_Pro — Upstox Historical Gap Repair

Purpose:
- Repair public.ohlc_intraday gap from 2026-04-03 onward
- Uses existing DB universe: DISTINCT exchange, symbol
- Maps DB symbols to Upstox complete.csv
- Inserts into existing Timescale hypertable only
- Uses ON CONFLICT DO NOTHING
- Resume-safe checkpoint
- Graceful stop before 03:20 IST
"""

import os
import csv
import json
import time
import argparse
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

import requests
import psycopg2
import psycopg2.extras


IST = ZoneInfo("Asia/Kolkata")

PROJECT_ROOT = "/mnt/e/Trading/TradingOS_Pro"
DEFAULT_INSTRUMENTS = "/mnt/e/Trading/complete.csv"
DEFAULT_CACHE = f"{PROJECT_ROOT}/cache"
DEFAULT_LOG_DIR = f"{PROJECT_ROOT}/logs"

DB_DSN_DEFAULT = "dbname=trading user=postgres password=StrongPass123 host=127.0.0.1 port=5433"

CUTOFF_HOUR = 3
CUTOFF_MINUTE = 20


def today_ist() -> date:
    return datetime.now(IST).date()


def now_ist() -> datetime:
    return datetime.now(IST)


def should_stop_for_cutoff() -> bool:
    n = now_ist()
    cutoff = n.replace(hour=CUTOFF_HOUR, minute=CUTOFF_MINUTE, second=0, microsecond=0)
    return n >= cutoff and n.hour < 6


def parse_args():
    p = argparse.ArgumentParser()

    p.add_argument("--start-date", default="2026-04-03")
    p.add_argument("--end-date", default=None)

    p.add_argument("--instruments", default=DEFAULT_INSTRUMENTS)
    p.add_argument("--token-path", required=True)

    p.add_argument("--db-dsn", default=DB_DSN_DEFAULT)

    p.add_argument("--exchange-filter", choices=["NSE", "BSE"], default=None)
    p.add_argument("--only", default=None)
    p.add_argument("--limit", type=int, default=0)

    p.add_argument("--chunk-days", type=int, default=25)
    p.add_argument("--sleep-sec", type=float, default=0.35)

    p.add_argument("--checkpoint", default=f"{DEFAULT_CACHE}/upstox_gap_repair_checkpoint.json")
    p.add_argument("--failed-log", default=f"{DEFAULT_LOG_DIR}/upstox_gap_repair_failed.csv")

    p.add_argument("--verbose", action="store_true")

    return p.parse_args()


def load_token(token_path):
    with open(token_path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)

    token = (
        data.get("access_token")
        or data.get("accessToken")
        or data.get("access-token")
    )

    if not token:
        raise RuntimeError("No access_token found in token file")

    return token


def load_upstox_mapping(path):
    """
    Creates mapping:
      ('NSE', tradingsymbol) -> instrument_key
      ('BSE', tradingsymbol) -> instrument_key
    """
    mapping = {}

    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            instrument_key = (row.get("instrument_key") or "").strip()
            symbol = (row.get("tradingsymbol") or "").strip().upper()
            exchange = (row.get("exchange") or "").strip().upper()
            instrument_type = (row.get("instrument_type") or "").strip().upper()

            if not instrument_key or not symbol or not exchange:
                continue

            if instrument_type != "EQUITY":
                continue

            if exchange == "NSE_EQ":
                mapping[("NSE", symbol)] = instrument_key

            elif exchange == "BSE_EQ":
                mapping[("BSE", symbol)] = instrument_key

    return mapping


def connect_db(dsn):
    return psycopg2.connect(dsn)


def load_db_universe(conn, exchange_filter=None, only=None, limit=0):
    sql = """
        SELECT DISTINCT exchange, symbol
        FROM public.ohlc_intraday
        WHERE interval = '1m'
    """
    params = []

    if exchange_filter:
        sql += " AND exchange = %s"
        params.append(exchange_filter)

    if only:
        sql += " AND UPPER(symbol) = %s"
        params.append(only.upper())

    sql += " ORDER BY exchange, symbol"

    if limit and limit > 0:
        sql += " LIMIT %s"
        params.append(limit)

    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    return [(r[0], r[1].upper()) for r in rows]


def load_checkpoint(path):
    if not os.path.exists(path):
        return {"completed": {}, "updated_at": None}

    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def save_checkpoint(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    state["updated_at"] = now_ist().isoformat()

    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    os.replace(tmp, path)


def task_key(exchange, symbol, start_date, end_date):
    return f"{exchange}:{symbol}:{start_date}:{end_date}"


def chunk_ranges(start_date: date, end_date: date, chunk_days: int):
    chunks = []
    cur = start_date

    while cur <= end_date:
        nxt = min(cur + timedelta(days=chunk_days - 1), end_date)
        chunks.append((cur, nxt))
        cur = nxt + timedelta(days=1)

    return chunks


def build_url(instrument_key, start_date, end_date):
    """
    Upstox V3 format:
    /v3/historical-candle/{instrument_key}/minutes/1/{to_date}/{from_date}
    """
    from urllib.parse import quote

    encoded = quote(instrument_key, safe="")
    base = "https://api.upstox.com"

    return (
        f"{base}/v3/historical-candle/"
        f"{encoded}/minutes/1/"
        f"{end_date.isoformat()}/"
        f"{start_date.isoformat()}"
    )


def fetch_upstox_candles(token, instrument_key, start_date, end_date, verbose=False):
    url = build_url(instrument_key, start_date, end_date)

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    if verbose:
        print(f"🌐 GET {url}")

    try:
        r = requests.get(url, headers=headers, timeout=45)
    except Exception as e:
        return [], f"REQUEST_ERROR: {e}"

    if r.status_code != 200:
        return [], f"HTTP_{r.status_code}: {r.text[:300]}"

    try:
        body = r.json()
    except Exception as e:
        return [], f"JSON_ERROR: {e}"

    candles = (body.get("data") or {}).get("candles") or []

    rows = []

    for c in candles:
        if len(c) < 6:
            continue

        try:
            ts_raw = c[0]
            ts_aware = datetime.fromisoformat(ts_raw)
            ts_ist_naive = ts_aware.astimezone(IST).replace(tzinfo=None)

            rows.append(
                (
                    ts_ist_naive,
                    float(c[1]),
                    float(c[2]),
                    float(c[3]),
                    float(c[4]),
                    int(c[5]),
                )
            )
        except Exception:
            continue

    return rows, None


INSERT_SQL = """
INSERT INTO public.ohlc_intraday
(
    exchange,
    symbol,
    interval,
    ts,
    open,
    high,
    low,
    close,
    volume
)
VALUES %s
ON CONFLICT (exchange, symbol, interval, ts)
DO NOTHING;
"""


def insert_rows(conn, exchange, symbol, rows):
    if not rows:
        return 0

    payload = [
        (
            exchange,
            symbol,
            "1m",
            ts,
            o,
            h,
            l,
            c,
            v,
        )
        for ts, o, h, l, c, v in rows
    ]

    with conn.cursor() as cur:
        psycopg2.extras.execute_values(
            cur,
            INSERT_SQL,
            payload,
            page_size=1000,
        )
        inserted = cur.rowcount

    conn.commit()
    return inserted if inserted is not None else 0


def log_failed(path, exchange, symbol, instrument_key, start_date, end_date, reason):
    os.makedirs(os.path.dirname(path), exist_ok=True)

    exists = os.path.exists(path)

    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)

        if not exists:
            writer.writerow(
                [
                    "ts",
                    "exchange",
                    "symbol",
                    "instrument_key",
                    "start_date",
                    "end_date",
                    "reason",
                ]
            )

        writer.writerow(
            [
                now_ist().isoformat(),
                exchange,
                symbol,
                instrument_key,
                start_date,
                end_date,
                reason,
            ]
        )


def main():
    args = parse_args()

    os.makedirs(DEFAULT_CACHE, exist_ok=True)
    os.makedirs(DEFAULT_LOG_DIR, exist_ok=True)

    start_date = datetime.strptime(args.start_date, "%Y-%m-%d").date()
    end_date = datetime.strptime(args.end_date, "%Y-%m-%d").date() if args.end_date else today_ist()

    if end_date > today_ist():
        end_date = today_ist()

    print("=" * 80)
    print("🚀 TradingOS Upstox Historical Gap Repair")
    print("=" * 80)
    print(f"📅 Range        : {start_date} → {end_date}")
    print(f"🗂 Instruments : {args.instruments}")
    print(f"🔐 Token path  : {args.token_path}")
    print(f"🧠 Checkpoint  : {args.checkpoint}")
    print(f"⏰ Cutoff      : 03:20 IST graceful stop")
    print("=" * 80)

    token = load_token(args.token_path)

    print("🔗 Connecting DB...")
    conn = connect_db(args.db_dsn)

    print("📚 Loading DB universe...")
    universe = load_db_universe(
        conn,
        exchange_filter=args.exchange_filter,
        only=args.only,
        limit=args.limit,
    )

    print(f"✅ DB universe loaded: {len(universe)} exchange-symbol pairs")

    print("📚 Loading Upstox mapping...")
    mapping = load_upstox_mapping(args.instruments)
    print(f"✅ Upstox equity mappings loaded: {len(mapping)}")

    state = load_checkpoint(args.checkpoint)
    completed = state.setdefault("completed", {})

    total_inserted = 0
    total_missing_map = 0
    total_failed = 0
    total_done = 0

    chunks = chunk_ranges(start_date, end_date, args.chunk_days)

    try:
        for idx, (exchange, symbol) in enumerate(universe, start=1):

            if should_stop_for_cutoff():
                print("🛑 03:20 IST cutoff reached. Saving checkpoint and exiting gracefully.")
                save_checkpoint(args.checkpoint, state)
                break

            instrument_key = mapping.get((exchange, symbol))

            if not instrument_key:
                total_missing_map += 1
                log_failed(
                    args.failed_log,
                    exchange,
                    symbol,
                    "",
                    start_date,
                    end_date,
                    "NO_UPSTOX_MAPPING",
                )
                continue

            print(f"\n📥 [{idx}/{len(universe)}] {exchange}:{symbol} → {instrument_key}")

            for c_start, c_end in chunks:

                if should_stop_for_cutoff():
                    print("🛑 03:20 IST cutoff reached. Saving checkpoint and exiting gracefully.")
                    save_checkpoint(args.checkpoint, state)
                    raise KeyboardInterrupt

                key = task_key(exchange, symbol, c_start, c_end)

                if completed.get(key):
                    if args.verbose:
                        print(f"⏭️ Already completed {key}")
                    continue

                rows, err = fetch_upstox_candles(
                    token,
                    instrument_key,
                    c_start,
                    c_end,
                    verbose=args.verbose,
                )

                if err:
                    total_failed += 1
                    print(f"❌ Fetch failed {exchange}:{symbol} {c_start}->{c_end}: {err[:160]}")
                    log_failed(
                        args.failed_log,
                        exchange,
                        symbol,
                        instrument_key,
                        c_start,
                        c_end,
                        err,
                    )
                    time.sleep(args.sleep_sec)
                    continue

                inserted = insert_rows(conn, exchange, symbol, rows)
                total_inserted += inserted

                completed[key] = {
                    "exchange": exchange,
                    "symbol": symbol,
                    "instrument_key": instrument_key,
                    "start": c_start.isoformat(),
                    "end": c_end.isoformat(),
                    "fetched_rows": len(rows),
                    "inserted_rows": inserted,
                    "completed_at": now_ist().isoformat(),
                }

                save_checkpoint(args.checkpoint, state)

                print(
                    f"✅ {exchange}:{symbol} {c_start}->{c_end} "
                    f"fetched={len(rows)} inserted={inserted}"
                )

                time.sleep(args.sleep_sec)

            total_done += 1

    except KeyboardInterrupt:
        print("\n🛑 Graceful stop requested. Checkpoint saved.")

    finally:
        save_checkpoint(args.checkpoint, state)
        conn.close()

        print("\n" + "=" * 80)
        print("📊 REPAIR SUMMARY")
        print("=" * 80)
        print(f"✅ Symbols processed       : {total_done}")
        print(f"🎯 Inserted rows           : {total_inserted}")
        print(f"🧩 Missing mappings        : {total_missing_map}")
        print(f"❌ Failed fetch chunks     : {total_failed}")
        print(f"🧠 Checkpoint              : {args.checkpoint}")
        print(f"📄 Failed log              : {args.failed_log}")
        print("=" * 80)


if __name__ == "__main__":
    main()
