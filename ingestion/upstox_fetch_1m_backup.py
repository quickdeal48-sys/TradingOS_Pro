# -*- coding: utf-8 -*-
"""
Upstox 1-minute historical fetcher (full drop-in)
- Clamps any window to "today" IST (prevents 2026 calls).
- Resumes per-symbol with state file in cache folder.
- Supports --start-date/--end-date or --days with --batch-days.
- Exchange filter (NSE/BSE), --only single symbol, sleeper gaps, holidays.
- Graceful Ctrl+C and auto-shutdown before 03:20 IST.
"""

import os, io, sys, csv, time, json, math, argparse, signal
from datetime import datetime, timedelta, date
from zoneinfo import ZoneInfo
import requests
import psycopg2
import psycopg2.extras

# ------------------------------
# Time / constants
# ------------------------------
IST = ZoneInfo("Asia/Kolkata")
TODAY_IST = lambda: datetime.now(IST).date()

# ------------------------------
# Arguments
# ------------------------------
def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--env", required=True, help="Path to .env style file (key=value lines)")
    p.add_argument("--start-date", help="YYYY-MM-DD (overrides --days)")
    p.add_argument("--end-date", help="YYYY-MM-DD (optional; default=today IST)")
    p.add_argument("--days", type=int, help="Total business-day span backward from today if --start-date omitted")
    p.add_argument("--batch-days", type=int, default=100, help="Business days per batch window")
    p.add_argument("--universe", type=int, default=5000, help="Max rows from instruments CSV")
    p.add_argument("--only", help="Only this symbol (NSE/BSE symbol)")
    p.add_argument("--exchange-filter", choices=["NSE","BSE"], help="Only one exchange")
    p.add_argument("--sleep-ms-between-days", type=int, default=100, help="Sleep between day requests")
    p.add_argument("--sleep-ms-between-symbols", type=int, default=200, help="Sleep between symbols")
    p.add_argument("--max-runtime-hours", type=float, default=0.0, help="Stop after N hours (0 = disable)")
    p.add_argument("--holidays-csv", help="CSV with ISO dates of exchange holidays to skip")
    p.add_argument("--verbose", action="store_true")
    return p.parse_args()

# ------------------------------
# .env loader
# ------------------------------
def load_env(path):
    env = {}
    with io.open(path, "r", encoding="utf-8-sig") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"): continue
            if "=" in s:
                k,v = s.split("=",1)
                env[k.strip()] = v.strip()
    return env

# ------------------------------
# Logging helpers
# ------------------------------
def log_info(msg, verbose=True):
    if verbose: print(msg)

def log_http(url, verbose):
    if verbose: print(f"[http] GET {url}")

def log_warn(msg, verbose=True):
    if verbose: print("[warn]", msg)

def log_ok(msg, verbose=True):
    if verbose: print("[ok]", msg)

def log_fatal(msg):
    print("[fatal]", msg, file=sys.stderr)

# ------------------------------
# Date helpers & clamps
# ------------------------------
def is_weekend(d: date) -> bool:
    return d.weekday() >= 5  # Sat=5, Sun=6

def clamp_date(d: date) -> date:
    """Never allow any computed date to go beyond today (IST)."""
    t = TODAY_IST()
    return min(d, t)

def clamp_window(start: date, end: date) -> tuple[date,date]:
    """Ensure [start, end] never goes beyond today and is sane."""
    t = TODAY_IST()
    if start > t: start = t
    if end > t: end = t
    return start, end

def next_bday(d: date, holidays) -> date:
    d = d + timedelta(days=1)
    while is_weekend(d) or (d.isoformat() in holidays):
        d = d + timedelta(days=1)
    return d

def bdays_from_end(end_date: date, business_days: int, holidays) -> date:
    """Go back N business days from end_date inclusive."""
    d = end_date
    count = 0
    while count < business_days - 1:
        d = d - timedelta(days=1)
        if not is_weekend(d) and (d.isoformat() not in holidays):
            count += 1
    return d

def load_holidays(path: str | None):
    s = set()
    if not path or not os.path.exists(path):
        return s
    with io.open(path, "r", encoding="utf-8-sig") as f:
        r = csv.reader(f)
        for row in r:
            if not row: continue
            dt = row[0].strip()
            if not dt or dt.lower().startswith("date"):  # skip header if any
                continue
            try:
                # accept many formats; normalize
                d = datetime.strptime(dt[:10], "%Y-%m-%d").date()
                s.add(d.isoformat())
            except Exception:
                # try alternate dd-mm-yyyy
                try:
                    d = datetime.strptime(dt[:10], "%d-%m-%Y").date()
                    s.add(d.isoformat())
                except Exception:
                    pass
    return s

# ------------------------------
# HTTP / Token
# ------------------------------
def load_token_headers(token_path: str):
    with io.open(token_path, "r", encoding="utf-8-sig") as f:
        tok = json.load(f)
    access_token = tok.get("access_token") or tok.get("accessToken") or tok.get("access-token")
    if not access_token:
        raise RuntimeError("access_token not found in token.json")
    return {
        "Authorization": f"Bearer {access_token}",
        "accept": "application/json"
    }

def upstox_url(base_url, instrument_key, day_iso):
    # v3 historical 1-min endpoint per-day
    return f"{base_url}/v3/historical-candle/{requests.utils.quote(instrument_key, safe='')}/minutes/1/{day_iso}/{day_iso}"

def fetch_day_1m(base_url, headers, instrument_key, d: date, verbose=False):
    day_iso = d.isoformat()
    url = upstox_url(base_url, instrument_key, day_iso)
    log_http(url, verbose)
    try:
        r = requests.get(url, headers=headers, timeout=30)
    except requests.exceptions.ReadTimeout:
        log_warn("read timeout", verbose)
        return []
    except requests.exceptions.ConnectionError:
        log_warn("connection error", verbose)
        return []
    if r.status_code != 200:
        # parse error code (silence UDAPI100500 noise)
        code = None
        try:
            body = r.json()
            code = (body.get("errors") or [{}])[0].get("errorCode")
        except Exception:
            pass
        if verbose and code not in {"UDAPI100500"}:
            txt = r.text
            if len(txt) > 200: txt = txt[:200]
            print(f"[warn] http {r.status_code} {txt}")
        return []

    try:
        body = r.json()
    except Exception:
        log_warn("bad json", verbose)
        return []
    # Expected: body["data"]["candles"] = [[ts,open,high,low,close,volume],...]
    data = (body.get("data") or {}).get("candles") or []
    rows = []
    for c in data:
        if not c or len(c) < 6: continue
        # ts like "2023-10-12T09:15:00+05:30"
        ts = c[0]
        try:
            # normalize to aware datetime (IST)
            tsdt = datetime.fromisoformat(ts)
        except Exception:
            # fallback: parse naive then attach IST
            tsdt = datetime.strptime(ts[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=IST)
        rows.append( (tsdt, float(c[1]), float(c[2]), float(c[3]), float(c[4]), int(c[5])) )
    return rows

# ------------------------------
# Instruments CSV
# ------------------------------
def load_instruments_csv(path, limit=None, only=None, exchange_filter=None, verbose=False):
    items = []
    with io.open(path, "r", encoding="utf-8-sig") as f:
        r = csv.DictReader(f)
        # expect: symbol,instrument_key,exchange
        for row in r:
            sym = (row.get("symbol") or row.get("nse_symbol") or row.get("bse_symbol") or "").strip()
            ikey = (row.get("instrument_key") or "").strip()
            exch = (row.get("exchange") or "").strip()
            if not sym or not ikey or not exch:
                continue
            if only and sym.upper() != only.upper():
                continue
            if exchange_filter and exch.upper() != exchange_filter.upper():
                continue
            items.append( (sym, ikey, exch) )
            if limit and len(items) >= limit:
                break
    if verbose:
        print(f"[info] universe size: {len(items)}")
        if items:
            print(f"[info] first 5:", items[:5])
    return items

# ------------------------------
# DB
# ------------------------------
DDL = """
CREATE TABLE IF NOT EXISTS ohlc_intraday(
  exchange    TEXT NOT NULL,
  symbol      TEXT NOT NULL,
  interval    TEXT NOT NULL,
  ts          TIMESTAMP NOT NULL,
  open        DOUBLE PRECISION,
  high        DOUBLE PRECISION,
  low         DOUBLE PRECISION,
  close       DOUBLE PRECISION,
  volume      BIGINT,
  trades      BIGINT,
  vwap        DOUBLE PRECISION,
  oi          BIGINT,
  PRIMARY KEY (exchange, symbol, interval, ts)
);
"""

UPSERT = """
INSERT INTO ohlc_intraday (exchange, symbol, interval, ts, open, high, low, close, volume)
VALUES (%(exchange)s, %(symbol)s, %(interval)s, %(ts)s, %(open)s, %(high)s, %(low)s, %(close)s, %(volume)s)
ON CONFLICT DO NOTHING;
"""

def ensure_db(conn):
    with conn.cursor() as cur:
        cur.execute(DDL)
    conn.commit()

def insert_rows(conn, exchange, symbol, instrument_key, rows):
    if not rows: return 0
    payload = []
    for ts, o,h,l,c,v in rows:
        payload.append({
            "exchange": exchange,
            "symbol": symbol,
            "instrument_key": instrument_key,
            "interval": "1m",
            "ts": ts,
            "open": o, "high": h, "low": l, "close": c, "volume": v
        })
    with conn.cursor() as cur:
        psycopg2.extras.execute_batch(cur, UPSERT, payload, page_size=500)
    conn.commit()
    return len(payload)


def load_backfill_items_db(conn, limit=None, only=None, exchange_filter=None, verbose=False):
    sql = """
        SELECT
            b.symbol,
            b.instrument_key,
            COALESCE(u.exchange, 'NSE') AS exchange,
            b.next_date
        FROM research.backfill_state b
        JOIN research.universe_master u
          ON b.instrument_key = u.instrument_key
        WHERE COALESCE(b.status,'PENDING') <> 'DONE'
          AND u.active = true
          AND b.instrument_key IS NOT NULL
    """
    params = []

    if only:
        sql += " AND b.symbol = %s"
        params.append(only.upper())

    if exchange_filter:
        sql += " AND COALESCE(u.exchange,'NSE') = %s"
        params.append(exchange_filter.upper())

    sql += " ORDER BY b.next_date ASC, b.symbol ASC"

    if limit and limit > 0:
        sql += " LIMIT %s"
        params.append(limit)

    with conn.cursor() as cur:
        cur.execute(sql, params)
        rows = cur.fetchall()

    items = [(r[0], r[1], r[2], r[3]) for r in rows]

    if verbose:
        print(f"[info] DB backfill queue size: {len(items)}")
        if items:
            print("[info] first 5:", items[:5])

    return items


def update_backfill_state(conn, instrument_key, next_date, last_loaded_date, bars_loaded, status="RUNNING"):
    with conn.cursor() as cur:
        cur.execute("""
            UPDATE research.backfill_state
            SET
                next_date = %s,
                last_loaded_date = %s,
                total_bars = COALESCE(total_bars,0) + %s,
                updated_at = now(),
                status = %s
            WHERE instrument_key = %s
        """, (next_date, last_loaded_date, bars_loaded, status, instrument_key))
    conn.commit()


def mark_backfill_done(conn, instrument_key):
    with conn.cursor() as cur:
        cur.execute("""
            UPDATE research.backfill_state
            SET
                status='DONE',
                updated_at=now()
            WHERE instrument_key=%s
        """, (instrument_key,))
    conn.commit()

def safe_get_listing_date(cur, symbol):
    """
    Try to get listing_date from stocks_ids using nse_symbol/bse_symbol. 
    If table/columns not present, return None.
    """
    try:
        cur.execute("""
            SELECT listing_date
            FROM stocks_ids
            WHERE nse_symbol=%s OR bse_symbol=%s
            LIMIT 1
        """, (symbol, symbol))
        r = cur.fetchone()
        return (r[0].date() if r and r[0] else None)
    except Exception:
        return None

# ------------------------------
# State (per symbol)
# ------------------------------
def state_path(cache_dir):
    os.makedirs(cache_dir, exist_ok=True)
    return os.path.join(cache_dir, "upstox_fetch_state.json")

def load_state(path):
    if not os.path.exists(path): return {}
    try:
        with io.open(path, "r", encoding="utf-8-sig") as f:
            return json.load(f)
    except Exception:
        return {}

def save_state(path, s):
    tmp = path + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2, default=str)
    os.replace(tmp, path)

def sym_key(exch, sym):
    return f"{exch}:{sym}".upper()

def clean_future_state(s):
    today = TODAY_IST().isoformat()
    changed = False
    for k, v in s.items():
        nd = (v or {}).get("next_date")
        if nd:
            try:
                if datetime.strptime(nd, "%Y-%m-%d").date() > TODAY_IST():
                    s[k]["next_date"] = today
                    changed = True
            except Exception:
                pass
    return changed

# ------------------------------
# 03:20 cutoff helper
# ------------------------------
def next_cutoff_0320_ist(now: datetime) -> datetime:
    # if time now < 03:20 today -> cutoff today; else cutoff tomorrow at 03:20
    cutoff_time = now.replace(hour=3, minute=20, second=0, microsecond=0)
    if now <= cutoff_time:
        return cutoff_time
    else:
        return cutoff_time + timedelta(days=1)

# ------------------------------
# Main
# ------------------------------
def main():
    args = parse_args()
    env = load_env(args.env)

    dsn = env.get("POSTGRES_DSN")
    if not dsn:
        log_fatal("POSTGRES_DSN missing in env file")
        sys.exit(1)

    token_path = env.get("UPSTOX_TOKEN_PATH")
    if not token_path or not os.path.exists(token_path):
        log_fatal(f"UPSTOX_TOKEN_PATH missing or not found: {token_path}")
        sys.exit(1)

    base_url = env.get("UPSTOX_BASE_URL", "https://api.upstox.com").rstrip("/")
    instruments_csv = env.get("UPSTOX_INSTRUMENTS", "")

    cache_dir = env.get("UPSTOX_CACHE_DIR", os.path.join(os.getcwd(), "cache"))
    os.makedirs(cache_dir, exist_ok=True)
    statefile = state_path(cache_dir)

    holidays = load_holidays(args.holidays_csv)
    if args.verbose:
        print("[info] universe source: research.backfill_state")
        print(f"[info] holidays loaded: {len(holidays)}")

    headers = load_token_headers(token_path)

    # DB connect
    conn = psycopg2.connect(dsn)
    ensure_db(conn)
    cur = conn.cursor()

    # Pre-calc cutoff and runtime end
    now = datetime.now(IST)
    cutoff_0320 = next_cutoff_0320_ist(now)
    if args.verbose:
        print(f"[info] 03:20 cutoff: {cutoff_0320.isoformat()}")

    end_runtime = None
    if args.max_runtime_hours and args.max_runtime_hours > 0:
        end_runtime = now + timedelta(hours=args.max_runtime_hours)

    # Load & clean state
    state = load_state(statefile)
    if clean_future_state(state):
        save_state(statefile, state)
        if args.verbose:
            print("[info] state had future dates — clamped to today")

    # Universe from PostgreSQL backfill queue
    items = load_backfill_items_db(
        conn,
        limit=args.universe,
        only=args.only,
        exchange_filter=args.exchange_filter,
        verbose=args.verbose
    )

    # Determine global date window
    user_start = None
    user_end = None
    if args.start_date:
        user_start = datetime.strptime(args.start_date, "%Y-%m-%d").date()
    if args.end_date:
        user_end = datetime.strptime(args.end_date, "%Y-%m-%d").date()
    if not user_end: user_end = TODAY_IST()
    user_end = clamp_date(user_end)

    if not user_start:
        # Use --days back from today if provided
        if args.days and args.days > 0:
            user_start = bdays_from_end(user_end, args.days, holidays)
        else:
            # default: 750 back
            user_start = bdays_from_end(user_end, 750, holidays)

    user_start, user_end = clamp_window(user_start, user_end)

    # Signal handling for Ctrl+C grace
    stop_flag = {"stop": False}
    def on_sigint(sig, frame):
        stop_flag["stop"] = True
        print("\n[stop] KeyboardInterrupt — exiting cleanly...")

    signal.signal(signal.SIGINT, on_sigint)

    total_inserted = 0
    for (symbol, instrument_key, exchange, db_next_date) in items:
        if stop_flag["stop"]:
            break

        # Time-based stops
        now = datetime.now(IST)
        if now >= cutoff_0320:
            print("[stop] 03:20 IST cutoff reached — exiting cleanly.")
            break
        if end_runtime and now >= end_runtime:
            print("[stop] max runtime reached — exiting.")
            break

        # Per-symbol start from PostgreSQL backfill_state
        key = sym_key(exchange, symbol)
        s = db_next_date or user_start
        if isinstance(s, str):
            s = datetime.strptime(s, "%Y-%m-%d").date()
        s = max(s, user_start)
        s = clamp_date(s)

        # Already beyond global end?
        if s > user_end:
            if args.verbose:
                print(f"[skip] up-to-date {symbol}: {s} > {user_end}")
            continue

        if args.verbose:
            print(f"[sym] {exchange}:{symbol} ({instrument_key})")

        # Batch loop until we reach user_end
        curr = s
        while curr <= user_end:
            if stop_flag["stop"]:
                break

            now = datetime.now(IST)
            if now >= cutoff_0320:
                print("[stop] 03:20 IST cutoff reached — exiting cleanly.")
                stop_flag["stop"] = True
                break
            if end_runtime and now >= end_runtime:
                print("[stop] max runtime reached — exiting.")
                stop_flag["stop"] = True
                break

            # Compute batch window by business days
            # take args.batch_days business days from curr, inclusive
            b_end = curr
            taken = 1
            while taken < args.batch_days:
                b_end = b_end + timedelta(days=1)
                if not is_weekend(b_end) and (b_end.isoformat() not in holidays):
                    taken += 1

            # clamp to user_end and today
            b_start, b_end = clamp_window(curr, min(b_end, user_end))
            if b_start > b_end:
                break

            if args.verbose:
                print(f"[batch] {symbol}: {b_start} → {b_end}  (size={args.batch_days})")

            # Day-by-day fetch
            inserted_this_batch = 0
            d = b_start
            while d <= b_end:
                if stop_flag["stop"]:
                    break
                if is_weekend(d) or (d.isoformat() in holidays):
                    d = d + timedelta(days=1)
                    continue

                rows = fetch_day_1m(base_url, headers, instrument_key, d, verbose=args.verbose)
                inserted = insert_rows(conn, exchange, symbol, instrument_key, rows)
                inserted_this_batch += inserted

                time.sleep(args.sleep_ms_between_days / 1000.0)
                d = d + timedelta(days=1)

            log_ok(f"{symbol}: inserted {inserted_this_batch} rows in this batch", args.verbose)
            total_inserted += inserted_this_batch

            # Advance curr to next business day after b_end
            nxt = next_bday(b_end, holidays)
            nxt = clamp_date(nxt)
            # Don't exceed user_end
            if nxt > user_end:
                nxt = user_end + timedelta(days=1)  # will exit loop
            # Save state.
            # Important: do NOT clamp final nxt back to today.
            # If nxt is user_end + 1, it must remain beyond user_end
            # so the loop exits and mark_backfill_done() runs.
            next_state_date = nxt
            state[key] = {"next_date": next_state_date.isoformat()}
            save_state(statefile, state)

            update_backfill_state(
                conn,
                instrument_key,
                next_state_date,
                b_end,
                inserted_this_batch,
                status="RUNNING"
            )

            if args.verbose:
                print(f"[state] {symbol}: next start -> {next_state_date}")

            # Sleep between symbols only when we finish all batches or stop
            curr = nxt

        if curr > user_end and not stop_flag["stop"]:
            mark_backfill_done(conn, instrument_key)

        time.sleep(args.sleep_ms_between_symbols / 1000.0)

    print(f"[done] total inserted rows: {total_inserted}")

if __name__ == "__main__":
    main()
