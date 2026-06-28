#!/usr/bin/env python3

import yfinance as yf
import psycopg2
import pandas as pd
from datetime import datetime

DSN = "dbname=trading user=postgres password=StrongPass123 host=127.0.0.1 port=5433"

INDEX_MAP = {
    "NIFTY 50": "^NSEI",
    "NIFTY BANK": "^NSEBANK",
    "INDIA VIX": "^INDIAVIX",
    "NIFTY IT": "^CNXIT",
    "NIFTY FMCG": "^CNXFMCG",
    "NIFTY PHARMA": "^CNXPHARMA",
    "NIFTY AUTO": "^CNXAUTO",
    "NIFTY METAL": "^CNXMETAL",
    "NIFTY REALTY": "^CNXREALTY",
    "NIFTY PSU BANK": "^CNXPSUBANK",
}


def get_conn():
    return psycopg2.connect(DSN)


def backup(conn):
    backup_name = "index_daily_backup_" + datetime.now().strftime("%Y%m%d_%H%M%S")

    with conn.cursor() as cur:
        cur.execute(f"""
            CREATE TABLE public.{backup_name} AS
            SELECT *
            FROM public.index_daily;
        """)

    conn.commit()
    print(f"✅ Backup created: {backup_name}")


def setup_stage(conn):
    with conn.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS public.index_daily_stage;")

        cur.execute("""
            CREATE TABLE public.index_daily_stage
            (
                LIKE public.index_daily INCLUDING DEFAULTS
            );
        """)

    conn.commit()


def insert_rows(conn, rows):
    if not rows:
        return 0

    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO public.index_daily_stage
            (
                index_name,
                trade_date,
                open,
                high,
                low,
                close,
                volume,
                turnover,
                source
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)
            ON CONFLICT DO NOTHING;
        """, rows)

    conn.commit()
    return len(rows)


def normalize_yahoo_df(df):
    if df.empty:
        return pd.DataFrame()

    if isinstance(df.columns, pd.MultiIndex):
        df.columns = df.columns.get_level_values(0)

    df = df.reset_index()
    df = df.loc[:, ~df.columns.duplicated()]

    # Handle both pandas behaviors
    if "Date" not in df.columns:
        if "index" in df.columns:
            df.rename(columns={"index": "Date"}, inplace=True)

    required = ["Date", "Open", "High", "Low", "Close", "Volume"]

    missing = [c for c in required if c not in df.columns]

    if missing:
        print("⚠️ Missing columns:", missing)
        print("Columns seen:", list(df.columns))
        return pd.DataFrame()

    return df


def fetch_symbol(index_name, ticker):
    print(f"\n🔄 Fetching {index_name} ({ticker})")

    try:
        df = yf.download(
            ticker,
            start="1990-01-01",
            end="2026-12-31",
            interval="1d",
            auto_adjust=False,
            progress=False,
            threads=False
        )

    except Exception as e:
        print(f"❌ Download failed: {e}")
        return []

    df = normalize_yahoo_df(df)

    if df.empty:
        print("⚠️ No usable data")
        return []

    rows = []

    for _, row in df.iterrows():
        try:
            if pd.isna(row["Date"]):
                continue

            if pd.isna(row["Close"]):
                continue

            rows.append((
                index_name,
                pd.to_datetime(row["Date"]).date(),
                float(row["Open"]) if pd.notna(row["Open"]) else None,
                float(row["High"]) if pd.notna(row["High"]) else None,
                float(row["Low"]) if pd.notna(row["Low"]) else None,
                float(row["Close"]) if pd.notna(row["Close"]) else None,
                float(row["Volume"]) if pd.notna(row["Volume"]) else None,
                None,
                "yahoo_finance"
            ))

        except Exception:
            continue

    print(f"✅ {len(rows):,} rows fetched")

    return rows


def final_swap(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT COUNT(*)
            FROM public.index_daily_stage;
        """)

        cnt = cur.fetchone()[0]

        if cnt < 1000:
            raise RuntimeError(
                f"Stage too small ({cnt} rows). Refusing overwrite."
            )

        cur.execute("TRUNCATE public.index_daily;")

        cur.execute("""
            INSERT INTO public.index_daily
            SELECT *
            FROM public.index_daily_stage;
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

    print(f"\n✅ index_daily rebuilt with {cnt:,} rows")


def verify(conn):
    with conn.cursor() as cur:
        cur.execute("""
            SELECT
                index_name,
                MIN(trade_date),
                MAX(trade_date),
                COUNT(*)
            FROM public.index_daily
            GROUP BY index_name
            ORDER BY index_name;
        """)

        rows = cur.fetchall()

    print("\n===== FINAL COVERAGE =====")

    for r in rows:
        print(r)


def main():
    conn = get_conn()

    backup(conn)
    setup_stage(conn)

    total = 0

    for index_name, ticker in INDEX_MAP.items():
        rows = fetch_symbol(index_name, ticker)
        total += insert_rows(conn, rows)

    print(f"\n📦 Total staged rows: {total:,}")

    final_swap(conn)
    verify(conn)

    conn.close()


if __name__ == "__main__":
    main()
