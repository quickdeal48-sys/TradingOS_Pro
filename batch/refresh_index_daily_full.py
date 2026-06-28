#!/usr/bin/env python3
import argparse
import time
import random
import requests
import psycopg2
from datetime import datetime, date, timedelta

DSN = "dbname=trading user=postgres password=StrongPass123 host=127.0.0.1 port=5433"

NSE_HOME = "https://www.nseindia.com"
NSE_INDEX_API = "https://www.nseindia.com/api/historical/indicesHistory"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/reports-indices-historical-index-data",
}


def dmy(d):
    return d.strftime("%d-%m-%Y")


def chunks(start, end, days=365):
    cur = start
    while cur <= end:
        nxt = min(cur + timedelta(days=days - 1), end)
        yield cur, nxt
        cur = nxt + timedelta(days=1)


def get_conn():
    return psycopg2.connect(DSN)


def init_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get(NSE_HOME, timeout=20)
    time.sleep(1)
    return s


def fetch_index(session, index_name, start, end):
    params = {
        "indexType": index_name,
        "from": dmy(start),
        "to": dmy(end),
    }

    r = session.get(NSE_INDEX_API, params=params, timeout=30)

    if r.status_code in (401, 403):
        session = init_session()
        r = session.get(NSE_INDEX_API, params=params, timeout=30)

    if r.status_code != 200:
        print(f"❌ {index_name} {start} to {end}: HTTP {r.status_code}")
        return []

    js = r.json()
    rows = js.get("data", []) or js.get("indexCloseOnlineRecords", [])

    out = []

    for x in rows:
        dt = (
            x.get("CH_TIMESTAMP")
            or x.get("HistoricalDate")
            or x.get("Date")
            or x.get("EOD_TIMESTAMP")
        )

        if not dt:
            continue

        for fmt in ("%d-%b-%Y", "%d-%m-%Y", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                trade_date = datetime.strptime(str(dt).strip(), fmt).date()
                break
            except Exception:
                trade_date = None

        if trade_date is None:
            continue

        def num(*keys):
            for k in keys:
                v = x.get(k)
                if v not in (None, "", "-"):
                    try:
                        return float(str(v).replace(",", ""))
                    except Exception:
                        pass
            return None

        open_v = num("OPEN_INDEX_VAL", "OPEN", "Open")
        high_v = num("HIGH_INDEX_VAL", "HIGH", "High")
        low_v = num("LOW_INDEX_VAL", "LOW", "Low")
        close_v = num("CLOSE_INDEX_VAL", "CLOSE", "Close", "Closing Index Value")

        volume = num("TRADED_QTY", "VOLUME", "Volume")
        turnover = num("TURN_OVER", "TURNOVER", "Turnover")

        if close_v is None:
            continue

        out.append(
            (
                index_name,
                trade_date,
                open_v,
                high_v,
                low_v,
                close_v,
                volume,
                turnover,
                "nse_full_rebuild",
            )
        )

    return out


def get_existing_indices(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT DISTINCT index_name
            FROM public.index_daily
            ORDER BY index_name;
        """)
        return [r[0] for r in cur.fetchall()]


def setup_tables(conn):
    with conn.cursor() as cur:
        cur.execute("""
            CREATE TABLE IF NOT EXISTS public.index_daily (
                index_name text NOT NULL,
                trade_date date NOT NULL,
                open double precision,
                high double precision,
                low double precision,
                close double precision,
                volume double precision,
                turnover double precision,
                source text DEFAULT 'index_history',
                loaded_at timestamptz DEFAULT now(),
                PRIMARY KEY (index_name, trade_date)
            );
        """)

        backup_name = "index_daily_backup_" + datetime.now().strftime("%Y%m%d_%H%M%S")

        cur.execute(f"""
            CREATE TABLE public.{backup_name} AS
            SELECT * FROM public.index_daily;
        """)

        cur.execute("""
            DROP TABLE IF EXISTS public.index_daily_rebuild_stage;
        """)

        cur.execute("""
            CREATE TABLE public.index_daily_rebuild_stage
            (LIKE public.index_daily INCLUDING DEFAULTS);
        """)

    conn.commit()
    print(f"✅ Backup created: public.{backup_name}")


def insert_stage(conn, rows):
    if not rows:
        return 0

    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO public.index_daily_rebuild_stage
            (
                index_name, trade_date, open, high, low, close,
                volume, turnover, source
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING;
        """, rows)

    conn.commit()
    return len(rows)


def final_swap(conn):
    with conn.cursor() as cur:
        cur.execute("SELECT COUNT(*) FROM public.index_daily_rebuild_stage;")
        stage_count = cur.fetchone()[0]

        if stage_count < 1000:
            raise RuntimeError(f"Stage table too small: {stage_count}. Refusing to replace index_daily.")

        cur.execute("TRUNCATE public.index_daily;")

        cur.execute("""
            INSERT INTO public.index_daily
            SELECT * FROM public.index_daily_rebuild_stage;
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_index_daily_date
            ON public.index_daily(trade_date);
        """)

        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_index_daily_name
            ON public.index_daily(index_name);
        """)

        cur.execute("ANALYZE public.index_daily;")

    conn.commit()
    print(f"✅ Rebuilt public.index_daily with {stage_count:,} rows")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from-date", default="1990-01-01")
    ap.add_argument("--to-date", default=date.today().strftime("%Y-%m-%d"))
    ap.add_argument("--sleep", type=float, default=0.7)
    ap.add_argument("--limit-indices", default="")
    args = ap.parse_args()

    start = datetime.strptime(args.from_date, "%Y-%m-%d").date()
    end = datetime.strptime(args.to_date, "%Y-%m-%d").date()

    conn = get_conn()
    setup_tables(conn)

    indices = get_existing_indices(conn)

    if args.limit_indices.strip():
        wanted = [x.strip().upper() for x in args.limit_indices.split(",") if x.strip()]
        indices = [x for x in indices if x.upper() in wanted]

    print(f"📊 Indices to rebuild: {len(indices)}")
    print(indices)

    session = init_session()

    total = 0

    for idx_name in indices:
        print(f"\n🔄 Fetching {idx_name}")

        idx_total = 0

        for a, b in chunks(start, end, 365):
            rows = fetch_index(session, idx_name, a, b)
            n = insert_stage(conn, rows)
            idx_total += n
            total += n

            print(f"  {a} → {b}: {n} rows")

            time.sleep(args.sleep + random.random() * 0.5)

        print(f"✅ {idx_name}: {idx_total} rows")

    print(f"\n📦 Total staged rows: {total:,}")

    final_swap(conn)

    with conn.cursor() as cur:
        cur.execute("""
            SELECT index_name, MIN(trade_date), MAX(trade_date), COUNT(*)
            FROM public.index_daily
            GROUP BY index_name
            ORDER BY index_name;
        """)
        rows = cur.fetchall()

    print("\n===== FINAL INDEX COVERAGE =====")
    for r in rows:
        print(r)

    conn.close()


if __name__ == "__main__":
    main()
