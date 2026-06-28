import json
import time
import requests
import pandas as pd
import psycopg2
from psycopg2.extras import execute_values
from datetime import datetime, date, timedelta

TOKEN_PATH = "/mnt/e/Trading/UpstoxToken/token.json"
UNIVERSE_PATH = "/mnt/e/Trading/Config/nse_cash_equity_only.csv"

DB = {
    "dbname": "trading",
    "user": "postgres",
    "port": 5433
}

START_DATE = "2026-05-06"
END_DATE = date.today().isoformat()

SLEEP_SEC = 0.35
BATCH_COMMIT = 1

TABLE = "public.ohlc_intraday"


def get_token():
    with open(TOKEN_PATH, "r") as f:
        return json.load(f)["access_token"]


def get_conn():
    return psycopg2.connect(**DB)


def ensure_table():
    sql = f"""
    CREATE TABLE IF NOT EXISTS {TABLE} (
        exchange text NOT NULL,
        symbol text NOT NULL,
        interval text NOT NULL,
        ts timestamp without time zone NOT NULL,
        open double precision,
        high double precision,
        low double precision,
        close double precision,
        volume bigint,
        trades bigint,
        vwap double precision,
        oi bigint,
        PRIMARY KEY (exchange, symbol, interval, ts)
    );
    """
    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()


def daterange(start, end):
    d = datetime.strptime(start, "%Y-%m-%d").date()
    e = datetime.strptime(end, "%Y-%m-%d").date()
    while d <= e:
        yield d
        d += timedelta(days=1)


def fetch_candles(token, instrument_key, d, retries=8):
    url = (
        f"https://api.upstox.com/v2/historical-candle/"
        f"{instrument_key}/1minute/{d.isoformat()}/{d.isoformat()}"
    )

    for attempt in range(retries):
        try:
            r = requests.get(
                url,
                headers={
                    "Authorization": f"Bearer {token}",
                    "Accept": "application/json",
                },
                timeout=30,
            )

            if r.status_code == 200:
                data = r.json()
                candles = data.get("data", {}).get("candles", [])
                return candles, None

            if r.status_code in (429, 500, 502, 503, 504):
                wait = min(60, 2 ** attempt)
                print(f"Retry HTTP {r.status_code} after {wait}s")
                time.sleep(wait)
                continue

            return None, f"{r.status_code}: {r.text[:200]}"

        except requests.exceptions.RequestException as e:
            wait = min(60, 2 ** attempt)
            print(f"Network retry after {wait}s: {e}")
            time.sleep(wait)

    return None, "Max retries exceeded"


def insert_rows(rows):
    if not rows:
        return 0

    sql = f"""
    INSERT INTO {TABLE}
    (exchange, symbol, interval, ts, open, high, low, close, volume, trades, vwap, oi)
    VALUES %s
    ON CONFLICT (exchange, symbol, interval, ts)
    DO UPDATE SET
        open = EXCLUDED.open,
        high = EXCLUDED.high,
        low = EXCLUDED.low,
        close = EXCLUDED.close,
        volume = EXCLUDED.volume,
        trades = EXCLUDED.trades,
        vwap = EXCLUDED.vwap,
        oi = EXCLUDED.oi;
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            execute_values(cur, sql, rows, page_size=5000)
        conn.commit()

    return len(rows)


def main():
    ensure_table()

    token = get_token()
    universe = pd.read_csv(UNIVERSE_PATH)

    required = {"instrument_key", "trading_symbol", "exchange"}
    missing = required - set(universe.columns)
    if missing:
        raise ValueError(f"Missing columns in universe: {missing}")

    universe = universe.dropna(subset=["instrument_key", "trading_symbol"])
    universe = universe[universe["segment"].astype(str).str.upper().eq("NSE_EQ")]

    print(f"Universe rows: {len(universe)}")
    print(f"Repair window: {START_DATE} to {END_DATE}")
    print(f"Target table: {TABLE}")

    total_inserted = 0
    total_errors = 0

    for idx, row in universe.iterrows():
        inst = str(row["instrument_key"]).strip()
        symbol = str(row["trading_symbol"]).strip()
        exchange = "NSE"

        print(f"\n[{idx+1}/{len(universe)}] {symbol} {inst}")

        for d in daterange(START_DATE, END_DATE):
            candles, err = fetch_candles(token, inst, d)

            if err:
                total_errors += 1
                print(f"  {d} ERROR {err}")
                time.sleep(SLEEP_SEC)
                continue

            rows = []
            for c in candles:
                # Upstox candle format:
                # [timestamp, open, high, low, close, volume, oi]
                ts_raw, o, h, l, cl, vol, oi = c[:7]
                ts = pd.to_datetime(ts_raw).tz_convert("Asia/Kolkata").tz_localize(None).to_pydatetime()

                rows.append((
                    exchange,
                    symbol,
                    "1m",
                    ts,
                    float(o) if o is not None else None,
                    float(h) if h is not None else None,
                    float(l) if l is not None else None,
                    float(cl) if cl is not None else None,
                    int(vol) if vol is not None else None,
                    None,
                    None,
                    int(oi) if oi is not None else None,
                ))

            n = insert_rows(rows)
            total_inserted += n
            print(f"  {d} rows={n}")

            time.sleep(SLEEP_SEC)

    print("\nDONE")
    print(f"Inserted/updated rows: {total_inserted:,}")
    print(f"Errors: {total_errors:,}")


if __name__ == "__main__":
    main()
