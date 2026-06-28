# -*- coding: utf-8 -*-

import os
import csv
import json
import time
import argparse
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from urllib.parse import quote

import requests
import psycopg2
import psycopg2.extras

IST = ZoneInfo("Asia/Kolkata")

PROJECT_ROOT = "/mnt/e/Trading/TradingOS_Pro"

DEFAULT_DHAN_UNIVERSE = "/mnt/e/Trading/Config/equity_universe.csv"
DEFAULT_UPSTOX_MASTER = "/mnt/e/Trading/complete.csv"

TARGET_TABLE = "public.nse_equity_1m_clean"

INVALID_KEY_CODE = "UDAPI100011"

MANUAL_ISIN_OVERRIDES = {
    # Known manual fixes
    "SIKKO": "INE112X01025",
    "ANGELONE": "INE732I01021",

    # Invalid instrument corrections
    "AHCL": "INE0Y8W01025",
    "AJMERA": "INE298G01035",
    "ANURAS": "INE930P01018",
    "AVROIND": "INE652Z01025",
    "BECTORFOOD": "INE495P01020",
    "BEML": "INE258A01016",
    "BHARATRAS": "INE838B01021",
    "CAMS": "INE596I01012",
    "DELPHIFX": "INE729L01017",
    "FCL": "INE045J01034",
    "GEEKAYWIRE": "INE669X01032",
    "GSPL": "INE246F01010",
    "KMEW": "INE0CJD01011",
    "KOTAKBANK": "INE237A01028",
    "MCX": "INE745G01035",
    "NUVAMA": "INE531F01033",
    "PASHUPATI": "INE124Y01028",
    "RADIOCITY": "INE919I01024",
    "SKMEGGPROD": "INE411D01023",
    "V2RETAIL": "INE945H01021",
    "VGL": "INE273D01027",
    "WEBELSOLAR": "INE855C01015",
}



MANUAL_ISIN_OVERRIDES = {
    "SIKKO": "INE112X01025",
    "ANGELONE": "INE732I01021",
}


def now_ist():
    return datetime.now(IST)


def should_stop():
    n = now_ist()
    return n.hour == 3 and n.minute >= 20


def parse_args():
    p = argparse.ArgumentParser()

    p.add_argument("--db-dsn", required=True)
    p.add_argument("--token-path", required=True)

    p.add_argument("--dhan-universe", default=DEFAULT_DHAN_UNIVERSE)
    p.add_argument("--upstox-master", default=DEFAULT_UPSTOX_MASTER)

    p.add_argument("--start-date", required=True)
    p.add_argument("--end-date", required=True)

    p.add_argument("--chunk-days", type=int, default=25)
    p.add_argument("--sleep-sec", type=float, default=0.35)
    p.add_argument("--limit", type=int, default=0)
    p.add_argument("--verbose", action="store_true")

    p.add_argument(
        "--checkpoint",
        default=f"{PROJECT_ROOT}/cache/nse_equity_2y_clean_checkpoint.json",
    )

    p.add_argument(
        "--failed-log",
        default=f"{PROJECT_ROOT}/logs/nse_equity_2y_clean_failed.csv",
    )

    p.add_argument(
        "--invalid-log",
        default=f"{PROJECT_ROOT}/logs/nse_equity_2y_invalid_instruments.csv",
    )

    p.add_argument(
        "--unmatched-log",
        default=f"{PROJECT_ROOT}/logs/nse_equity_2y_unmatched_symbols.csv",
    )

    return p.parse_args()


def load_token(path):
    with open(path, "r", encoding="utf-8-sig") as f:
        data = json.load(f)

    token = data.get("access_token") or data.get("accessToken")

    if not token:
        raise RuntimeError("No access_token found in token file")

    return token


def valid_isin_from_key(instrument_key):
    if not instrument_key:
        return None

    if not instrument_key.startswith("NSE_EQ|"):
        return None

    parts = instrument_key.split("|", 1)

    if len(parts) != 2:
        return None

    isin = parts[1].strip().upper()

    if len(isin) != 12:
        return None

    if not isin.startswith("INE"):
        return None

    return isin


def make_instrument_key(isin):
    isin = (isin or "").strip().upper()
    if len(isin) == 12 and isin.startswith("INE"):
        return f"NSE_EQ|{isin}"
    return None


def load_dhan_curated_symbols(path):
    symbols = []

    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            symbol = (row.get("symbol") or "").strip().upper()
            instrument_type = (row.get("instrument_type") or "").strip().upper()
            quality = (row.get("quality") or "").strip().upper()

            if not symbol:
                continue

            if instrument_type != "EQUITY":
                continue

            if quality and quality != "HIGH":
                continue

            symbols.append(symbol)

    return sorted(set(symbols))


def load_upstox_equity_map(path):
    mapping = {}

    with open(path, "r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)

        for row in reader:
            exchange = (row.get("exchange") or "").strip().upper()
            instrument_type = (row.get("instrument_type") or "").strip().upper()
            symbol = (row.get("tradingsymbol") or "").strip().upper()
            name = (row.get("name") or "").strip().upper()
            instrument_key = (row.get("instrument_key") or "").strip()

            if exchange != "NSE_EQ":
                continue

            if instrument_type != "EQUITY":
                continue

            if not symbol:
                continue

            if symbol in MANUAL_ISIN_OVERRIDES:
                corrected_key = make_instrument_key(MANUAL_ISIN_OVERRIDES[symbol])
                if corrected_key:
                    instrument_key = corrected_key

            isin = valid_isin_from_key(instrument_key)

            if not isin:
                continue

            final_isin = isin
            final_key = instrument_key

            if symbol in MANUAL_ISIN_OVERRIDES:
                override_isin = MANUAL_ISIN_OVERRIDES[symbol]
                final_isin = override_isin
                final_key = f"NSE_EQ|{override_isin}"

            mapping[symbol] = {
                "exchange": "NSE",
                "symbol": symbol,
                "isin": final_isin,
                "instrument_key": final_key,
                "company_name": name,
            }
    return mapping


def write_unmatched(path, unmatched):
    os.makedirs(os.path.dirname(path), exist_ok=True)

    with open(path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["symbol"])

        for s in unmatched:
            writer.writerow([s])


def build_universe(dhan_universe_path, upstox_master_path, unmatched_log, limit=0):
    dhan_symbols = load_dhan_curated_symbols(dhan_universe_path)
    upstox_map = load_upstox_equity_map(upstox_master_path)

    universe = []
    unmatched = []

    for sym in dhan_symbols:
        item = upstox_map.get(sym)

        if not item:
            unmatched.append(sym)
            continue

        universe.append(item)

        if limit and len(universe) >= limit:
            break

    write_unmatched(unmatched_log, unmatched)

    print(f"✅ Dhan curated symbols : {len(dhan_symbols)}")
    print(f"✅ Upstox NSE mappings  : {len(upstox_map)}")
    print(f"✅ Final clean universe : {len(universe)}")
    print(f"⚠️ Unmatched symbols    : {len(unmatched)}")
    print(f"📄 Unmatched log        : {unmatched_log}")

    return universe


def ensure_table(conn):
    with conn.cursor() as cur:
        cur.execute(f"""
        CREATE TABLE IF NOT EXISTS {TARGET_TABLE}
        (
            exchange TEXT NOT NULL,
            symbol TEXT NOT NULL,
            isin TEXT NOT NULL,
            instrument_key TEXT NOT NULL,
            company_name TEXT,
            ts TIMESTAMP NOT NULL,
            open DOUBLE PRECISION,
            high DOUBLE PRECISION,
            low DOUBLE PRECISION,
            close DOUBLE PRECISION,
            volume BIGINT,
            created_at TIMESTAMP DEFAULT NOW(),
            PRIMARY KEY (isin, ts)
        );
        """)

        cur.execute("CREATE EXTENSION IF NOT EXISTS timescaledb;")

        cur.execute("""
        SELECT create_hypertable(
            'public.nse_equity_1m_clean',
            'ts',
            chunk_time_interval => interval '7 days',
            if_not_exists => TRUE
        );
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_nse_equity_1m_clean_symbol_ts
        ON public.nse_equity_1m_clean(symbol, ts DESC);
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_nse_equity_1m_clean_ts
        ON public.nse_equity_1m_clean(ts DESC);
        """)

        cur.execute("""
        CREATE INDEX IF NOT EXISTS idx_nse_equity_1m_clean_instrument_ts
        ON public.nse_equity_1m_clean(instrument_key, ts DESC);
        """)

    conn.commit()


def build_url(instrument_key, start_dt, end_dt):
    encoded = quote(instrument_key, safe="")

    return (
        f"https://api.upstox.com/v3/historical-candle/"
        f"{encoded}/minutes/1/"
        f"{end_dt.isoformat()}/"
        f"{start_dt.isoformat()}"
    )


def is_invalid_key_error(err):
    if not err:
        return False
    return INVALID_KEY_CODE in err or "Invalid Instrument key" in err


def fetch_chunk(token, instrument_key, start_dt, end_dt, verbose=False):
    url = build_url(instrument_key, start_dt, end_dt)

    if verbose:
        print("🌐 GET", url)

    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }

    try:
        r = requests.get(url, headers=headers, timeout=45)
    except Exception as e:
        return [], f"REQUEST_ERROR: {e}"

    if r.status_code != 200:
        return [], f"HTTP_{r.status_code}: {r.text[:500]}"

    try:
        body = r.json()
    except Exception as e:
        return [], f"JSON_ERROR: {e}"

    candles = body.get("data", {}).get("candles", [])

    rows = []

    for c in candles:
        try:
            ts = datetime.fromisoformat(c[0]).astimezone(IST).replace(tzinfo=None)

            rows.append((
                ts,
                float(c[1]),
                float(c[2]),
                float(c[3]),
                float(c[4]),
                int(c[5]),
            ))
        except Exception:
            continue

    return rows, None


INSERT_SQL = f"""
INSERT INTO {TARGET_TABLE}
(
    exchange,
    symbol,
    isin,
    instrument_key,
    company_name,
    ts,
    open,
    high,
    low,
    close,
    volume
)
VALUES %s
ON CONFLICT (isin, ts)
DO NOTHING;
"""


def insert_rows(conn, item, rows):
    if not rows:
        return 0

    payload = [
        (
            item["exchange"],
            item["symbol"],
            item["isin"],
            item["instrument_key"],
            item["company_name"],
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


def chunk_dates(start_dt, end_dt, chunk_days):
    cur = start_dt

    while cur <= end_dt:
        nxt = min(cur + timedelta(days=chunk_days - 1), end_dt)
        yield cur, nxt
        cur = nxt + timedelta(days=1)


def load_checkpoint(path):
    if not os.path.exists(path):
        return {"completed": {}, "invalid_instruments": {}, "updated_at": None}

    with open(path, "r", encoding="utf-8") as f:
        state = json.load(f)

    state.setdefault("completed", {})
    state.setdefault("invalid_instruments", {})
    state.setdefault("updated_at", None)

    return state


def save_checkpoint(path, state):
    os.makedirs(os.path.dirname(path), exist_ok=True)

    state["updated_at"] = now_ist().isoformat()

    tmp = path + ".tmp"

    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2)

    os.replace(tmp, path)


def task_key(isin, start_dt, end_dt):
    return f"{isin}:{start_dt}:{end_dt}"


def log_failed(path, item, start_dt, end_dt, reason):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exists = os.path.exists(path)

    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)

        if not exists:
            writer.writerow([
                "ts",
                "symbol",
                "isin",
                "instrument_key",
                "start_date",
                "end_date",
                "reason",
            ])

        writer.writerow([
            now_ist().isoformat(),
            item["symbol"],
            item["isin"],
            item["instrument_key"],
            start_dt,
            end_dt,
            reason,
        ])


def log_invalid(path, item, reason):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    exists = os.path.exists(path)

    with open(path, "a", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)

        if not exists:
            writer.writerow([
                "ts",
                "symbol",
                "isin",
                "instrument_key",
                "company_name",
                "reason",
            ])

        writer.writerow([
            now_ist().isoformat(),
            item["symbol"],
            item["isin"],
            item["instrument_key"],
            item.get("company_name", ""),
            reason,
        ])


def main():
    args = parse_args()

    os.makedirs(f"{PROJECT_ROOT}/cache", exist_ok=True)
    os.makedirs(f"{PROJECT_ROOT}/logs", exist_ok=True)

    start_dt = datetime.strptime(args.start_date, "%Y-%m-%d").date()
    end_dt = datetime.strptime(args.end_date, "%Y-%m-%d").date()

    print("=" * 90)
    print("🚀 TradingOS Clean NSE Equity 2-Year Loader")
    print("=" * 90)
    print(f"📅 Range        : {start_dt} → {end_dt}")
    print(f"📄 Dhan universe: {args.dhan_universe}")
    print(f"📄 Upstox master: {args.upstox_master}")
    print(f"📌 Target table : {TARGET_TABLE}")
    print(f"🧠 Checkpoint   : {args.checkpoint}")
    print(f"⏰ Cutoff       : 03:20 IST")
    print("=" * 90)

    token = load_token(args.token_path)

    universe = build_universe(
        args.dhan_universe,
        args.upstox_master,
        args.unmatched_log,
        args.limit,
    )

    if not universe:
        print("❌ Empty universe. Stop.")
        return

    conn = psycopg2.connect(args.db_dsn)
    ensure_table(conn)

    chunks = list(chunk_dates(start_dt, end_dt, args.chunk_days))

    state = load_checkpoint(args.checkpoint)
    completed = state.setdefault("completed", {})
    invalid_instruments = state.setdefault("invalid_instruments", {})

    total_inserted = 0
    total_failed = 0
    total_invalid_skipped = 0
    symbols_done = 0

    try:
        for idx, item in enumerate(universe, start=1):

            if should_stop():
                print("🛑 03:20 IST cutoff reached. Saving checkpoint.")
                save_checkpoint(args.checkpoint, state)
                break

            symbol = item["symbol"]
            isin = item["isin"]
            instrument_key = item["instrument_key"]

            print(
                f"\n📥 [{idx}/{len(universe)}] "
                f"{symbol} | {isin} | {instrument_key}"
            )

            if instrument_key in invalid_instruments or isin in invalid_instruments:
                total_invalid_skipped += 1
                reason = invalid_instruments.get(instrument_key) or invalid_instruments.get(isin)
                print(f"🚫 Skipping known invalid instrument: {symbol} | {instrument_key} | {reason}")
                symbols_done += 1
                continue

            symbol_invalid = False

            for cstart, cend in chunks:

                if should_stop():
                    print("🛑 03:20 IST cutoff reached. Saving checkpoint.")
                    save_checkpoint(args.checkpoint, state)
                    raise KeyboardInterrupt

                if symbol_invalid:
                    break

                key = task_key(isin, cstart, cend)

                if completed.get(key):
                    if args.verbose:
                        print(f"⏭️ Already done {key}")
                    continue

                rows, err = fetch_chunk(
                    token,
                    instrument_key,
                    cstart,
                    cend,
                    args.verbose,
                )

                if err:
                    total_failed += 1
                    print(f"❌ Failed {symbol} {cstart}->{cend}: {err[:160]}")
                    log_failed(args.failed_log, item, cstart, cend, err)

                    if is_invalid_key_error(err):
                        reason = f"PERMANENT_INVALID_INSTRUMENT: {err[:300]}"
                        print(f"🚫 Permanent invalid instrument. Skipping remaining chunks: {symbol} | {instrument_key}")

                        invalid_record = {
                            "symbol": symbol,
                            "isin": isin,
                            "instrument_key": instrument_key,
                            "reason": reason,
                            "marked_at": now_ist().isoformat(),
                        }

                        invalid_instruments[instrument_key] = invalid_record
                        invalid_instruments[isin] = invalid_record

                        log_invalid(args.invalid_log, item, reason)
                        save_checkpoint(args.checkpoint, state)

                        symbol_invalid = True
                        total_invalid_skipped += 1
                        break

                    save_checkpoint(args.checkpoint, state)
                    time.sleep(args.sleep_sec)
                    continue

                inserted = insert_rows(conn, item, rows)
                total_inserted += inserted

                completed[key] = {
                    "symbol": symbol,
                    "isin": isin,
                    "instrument_key": instrument_key,
                    "start": cstart.isoformat(),
                    "end": cend.isoformat(),
                    "fetched_rows": len(rows),
                    "inserted_rows": inserted,
                    "completed_at": now_ist().isoformat(),
                }

                save_checkpoint(args.checkpoint, state)

                print(
                    f"✅ {symbol} {cstart}->{cend} "
                    f"fetched={len(rows)} inserted={inserted}"
                )

                time.sleep(args.sleep_sec)

            symbols_done += 1

    except KeyboardInterrupt:
        print("\n🛑 Graceful stop requested. Checkpoint saved.")

    finally:
        save_checkpoint(args.checkpoint, state)
        conn.close()

        print("\n" + "=" * 90)
        print("📊 CLEAN NSE 2Y LOAD SUMMARY")
        print("=" * 90)
        print(f"✅ Symbols completed       : {symbols_done}")
        print(f"🎯 Inserted rows           : {total_inserted}")
        print(f"❌ Failed chunks           : {total_failed}")
        print(f"🚫 Invalid instruments skip: {total_invalid_skipped}")
        print(f"🧠 Checkpoint              : {args.checkpoint}")
        print(f"📄 Failed log              : {args.failed_log}")
        print(f"📄 Invalid log             : {args.invalid_log}")
        print(f"📄 Unmatched log           : {args.unmatched_log}")
        print("=" * 90)


if __name__ == "__main__":
    main()
