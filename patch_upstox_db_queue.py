from pathlib import Path

p = Path("ingestion/upstox_fetch_1m_backup.py")
s = p.read_text(encoding="utf-8-sig")

# 1) Existing DB table has no instrument_key column, so insert into existing OHLCV schema.
s = s.replace(
"""UPSERT = \"\"\"
INSERT INTO ohlc_intraday (exchange, symbol, instrument_key, interval, ts, open, high, low, close, volume)
VALUES (%(exchange)s, %(symbol)s, %(instrument_key)s, %(interval)s, %(ts)s, %(open)s, %(high)s, %(low)s, %(close)s, %(volume)s)
ON CONFLICT DO NOTHING;
\"\"\"""",
"""UPSERT = \"\"\"
INSERT INTO ohlc_intraday (exchange, symbol, interval, ts, open, high, low, close, volume)
VALUES (%(exchange)s, %(symbol)s, %(interval)s, %(ts)s, %(open)s, %(high)s, %(low)s, %(close)s, %(volume)s)
ON CONFLICT DO NOTHING;
\"\"\""""
)

# 2) Replace DDL with existing-table-compatible DDL.
s = s.replace(
"""DDL = \"\"\"
CREATE TABLE IF NOT EXISTS ohlc_intraday(
  exchange    TEXT NOT NULL,
  symbol      TEXT NOT NULL,
  instrument_key TEXT NOT NULL,
  interval    TEXT NOT NULL,
  ts          TIMESTAMPTZ NOT NULL,
  open        NUMERIC,
  high        NUMERIC,
  low         NUMERIC,
  close       NUMERIC,
  volume      BIGINT,
  PRIMARY KEY (exchange, symbol, instrument_key, interval, ts)
);
\"\"\"""",
"""DDL = \"\"\"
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
\"\"\""""
)

# 3) Add DB-backed queue helpers after insert_rows().
anchor = """def insert_rows(conn, exchange, symbol, instrument_key, rows):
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
"""

replacement = anchor + r'''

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
'''
s = s.replace(anchor, replacement)

# 4) Remove hard dependency on UPSTOX_INSTRUMENTS CSV.
old = """    instruments_csv = env.get("UPSTOX_INSTRUMENTS")
    if not instruments_csv or not os.path.exists(instruments_csv):
        log_fatal(f"UPSTOX_INSTRUMENTS missing or not found: {instruments_csv}")
        sys.exit(1)
"""
s = s.replace(old, """    instruments_csv = env.get("UPSTOX_INSTRUMENTS", "")
""")

# 5) Replace verbose print for instruments CSV.
s = s.replace(
"""        print(f"[info] instruments CSV: {instruments_csv}")""",
"""        print("[info] universe source: research.backfill_state")"""
)

# 6) Replace CSV item loading with DB queue loading.
old = """    # Universe
    items = load_instruments_csv(
        instruments_csv,
        limit=args.universe,
        only=args.only,
        exchange_filter=args.exchange_filter,
        verbose=args.verbose
    )
"""
new = """    # Universe from PostgreSQL backfill queue
    items = load_backfill_items_db(
        conn,
        limit=args.universe,
        only=args.only,
        exchange_filter=args.exchange_filter,
        verbose=args.verbose
    )
"""
s = s.replace(old, new)

# 7) Loop now receives next_date from DB.
s = s.replace(
"""    for (symbol, instrument_key, exchange) in items:""",
"""    for (symbol, instrument_key, exchange, db_next_date) in items:"""
)

# 8) Replace per-symbol start logic with DB next_date.
old = """        # Per-symbol start from state or user_start
        key = sym_key(exchange, symbol)
        if key in state and "next_date" in state[key]:
            s = datetime.strptime(state[key]["next_date"], "%Y-%m-%d").date()
        else:
            # if listing_date present, start = max(listing_date, user_start)
            ld = safe_get_listing_date(cur, symbol)
            s = user_start
            if ld:
                s = max(s, ld)
        s = clamp_date(s)
"""
new = """        # Per-symbol start from PostgreSQL backfill_state
        key = sym_key(exchange, symbol)
        s = db_next_date or user_start
        if isinstance(s, str):
            s = datetime.strptime(s, "%Y-%m-%d").date()
        s = max(s, user_start)
        s = clamp_date(s)
"""
s = s.replace(old, new)

# 9) After each batch, update DB state too.
old = """            state[key] = {"next_date": min(nxt, TODAY_IST()).isoformat()}
            save_state(statefile, state)
            if args.verbose:
                print(f"[state] {symbol}: next start -> {state[key]['next_date']}")
"""
new = """            next_state_date = min(nxt, TODAY_IST())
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
"""
s = s.replace(old, new)

# 10) Mark DONE if symbol completed.
old = """        time.sleep(args.sleep_ms_between_symbols / 1000.0)
"""
new = """        if curr > user_end and not stop_flag["stop"]:
            mark_backfill_done(conn, instrument_key)

        time.sleep(args.sleep_ms_between_symbols / 1000.0)
"""
s = s.replace(old, new)

p.write_text(s, encoding="utf-8")
print("PATCHED:", p)
