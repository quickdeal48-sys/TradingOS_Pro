# -*- coding: utf-8 -*-
import os
import argparse
import requests
import psycopg2
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

IST = ZoneInfo("Asia/Kolkata")

DB_DSN = os.getenv(
    "DB_DSN",
    "dbname=trading user=postgres host=127.0.0.1 port=5433"
)

TELEGRAM_BOT_TOKEN = os.getenv("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT_ID = os.getenv("TELEGRAM_CHAT_ID", "")


def today_ist():
    return datetime.now(IST).date()


def parse_date(s):
    return datetime.strptime(s, "%Y-%m-%d").date()


def daterange(start, end):
    cur = start
    while cur <= end:
        yield cur
        cur += timedelta(days=1)


def is_weekend(d):
    return d.weekday() >= 5


def connect():
    return psycopg2.connect(DB_DSN)


def send_telegram(msg):
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    try:
        requests.post(
            f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage",
            json={"chat_id": TELEGRAM_CHAT_ID, "text": msg},
            timeout=10,
        )
    except Exception:
        pass


def scalar(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params or ())
        return cur.fetchone()[0]


def exec_sql(conn, sql, params=None):
    with conn.cursor() as cur:
        cur.execute(sql, params or ())
    conn.commit()


def audit(conn, source_table, symbol, trading_day, status):
    exec_sql(
        conn,
        """
        INSERT INTO data_ops.eod_gap_audit
        (run_ts, source_table, symbol, trading_day, status)
        VALUES (NOW(), %s, %s, %s, %s)
        """,
        (source_table, symbol, trading_day, status),
    )


def source_count(conn, table, d):
    return scalar(conn, f"SELECT COUNT(*) FROM {table} WHERE trade_date=%s", (d,))


def rebuild_eq_daily(conn, d):
    exec_sql(
        conn,
        """
        INSERT INTO public.eq_daily
        (symbol, security_id, trade_date, open, high, low, close, volume)
        SELECT
            symbol,
            COALESCE(isin, symbol),
            trade_date,
            open,
            high,
            low,
            close,
            volume
        FROM public.nse_cash_eod
        WHERE trade_date=%s AND series='EQ'
        ON CONFLICT (security_id, trade_date)
        DO UPDATE SET
            symbol=EXCLUDED.symbol,
            open=EXCLUDED.open,
            high=EXCLUDED.high,
            low=EXCLUDED.low,
            close=EXCLUDED.close,
            volume=EXCLUDED.volume
        """,
        (d,),
    )


def rebuild_eq_eod(conn, d):
    exec_sql(
        conn,
        """
        INSERT INTO public.eq_eod
        (ts, symbol, open, high, low, close, volume)
        SELECT
            trade_date::timestamp,
            symbol,
            open,
            high,
            low,
            close,
            volume
        FROM public.nse_cash_eod
        WHERE trade_date=%s AND series='EQ'
        ON CONFLICT (symbol, ts)
        DO UPDATE SET
            open=EXCLUDED.open,
            high=EXCLUDED.high,
            low=EXCLUDED.low,
            close=EXCLUDED.close,
            volume=EXCLUDED.volume
        """,
        (d,),
    )


def rebuild_equity_adjusted_daily(conn, d):
    exec_sql(
        conn,
        """
        INSERT INTO public.equity_adjusted_daily
        (symbol, trade_date, open, high, low, close, adj_close, volume, source, loaded_at)
        SELECT
            symbol,
            trade_date,
            open,
            high,
            low,
            close,
            close,
            volume,
            'nse_cash_eod_no_ca_adjustment',
            NOW()
        FROM public.nse_cash_eod
        WHERE trade_date=%s AND series='EQ'
        ON CONFLICT (symbol, trade_date)
        DO UPDATE SET
            open=EXCLUDED.open,
            high=EXCLUDED.high,
            low=EXCLUDED.low,
            close=EXCLUDED.close,
            adj_close=EXCLUDED.adj_close,
            volume=EXCLUDED.volume,
            source=EXCLUDED.source,
            loaded_at=NOW()
        """,
        (d,),
    )


def rebuild_ohlc_eod(conn, d):
    exec_sql(
        conn,
        """
        INSERT INTO public.ohlc_eod
        (symbol, date, open, high, low, close, volume, exchange)
        SELECT
            symbol,
            trade_date,
            open,
            high,
            low,
            close,
            volume::numeric,
            'NSE'
        FROM public.nse_cash_eod
        WHERE trade_date=%s AND series='EQ'
        ON CONFLICT (symbol, date, exchange)
        DO UPDATE SET
            open=EXCLUDED.open,
            high=EXCLUDED.high,
            low=EXCLUDED.low,
            close=EXCLUDED.close,
            volume=EXCLUDED.volume
        """,
        (d,),
    )

    exec_sql(
        conn,
        """
        INSERT INTO public.ohlc_eod
        (symbol, date, open, high, low, close, volume, exchange)
        SELECT
            sc_code::text,
            trade_date,
            open,
            high,
            low,
            close,
            no_of_shrs::numeric,
            'BSE'
        FROM public.bse_cash_eod
        WHERE trade_date=%s
        ON CONFLICT (symbol, date, exchange)
        DO UPDATE SET
            open=EXCLUDED.open,
            high=EXCLUDED.high,
            low=EXCLUDED.low,
            close=EXCLUDED.close,
            volume=EXCLUDED.volume
        """,
        (d,),
    )


def rebuild_ohlc_1d_nse(conn, d):
    exec_sql(conn, "DELETE FROM public.ohlc_1d_nse WHERE ts=%s", (d,))

    exec_sql(
        conn,
        """
        INSERT INTO public.ohlc_1d_nse
        (symbol, ts, open, high, low, close, volume, trades, traded_value, isin, instrument_key)
        SELECT
            symbol,
            trade_date,
            open,
            high,
            low,
            close,
            volume,
            total_trades,
            turnover,
            isin,
            CASE WHEN isin IS NOT NULL THEN 'NSE_EQ|' || isin ELSE NULL END
        FROM public.nse_cash_eod
        WHERE trade_date=%s AND series='EQ'
        """,
        (d,),
    )


def rebuild_vwap_delivery(conn, d):
    exec_sql(
        conn,
        """
        INSERT INTO public.eod_vwap_delivery
        (
            symbol, trade_date, series, prev_close, open, high, low,
            last, close, vwap, volume, turnover, trades,
            deliverable_volume, pct_deliverable, source, loaded_at
        )
        SELECT
            symbol,
            trade_date,
            series,
            prevclose,
            open,
            high,
            low,
            last,
            close,
            CASE WHEN volume > 0 THEN turnover / volume ELSE NULL END,
            volume::numeric,
            turnover,
            total_trades::numeric,
            NULL,
            NULL,
            'nse_cash_eod_vwap_only',
            NOW()
        FROM public.nse_cash_eod
        WHERE trade_date=%s
          AND series='EQ'
        ON CONFLICT (symbol, trade_date)
        DO UPDATE SET
            vwap=EXCLUDED.vwap,
            volume=EXCLUDED.volume,
            turnover=EXCLUDED.turnover,
            loaded_at=NOW()
        """,
        (d,),
    )


def validate_day(conn, d):
    tables = [
        "public.nse_cash_eod",
        "public.bse_cash_eod",
        "public.nse_fo_eod",
        "public.mcx_eod",
        "public.eq_daily",
        "public.eq_eod",
        "public.ohlc_eod",
        "public.ohlc_1d_nse",
        "public.equity_adjusted_daily",
        "public.eod_vwap_delivery",
    ]

    rows = {}

    for t in tables:
        if t == "public.eq_eod":
            cnt = scalar(conn, f"SELECT COUNT(*) FROM {t} WHERE ts::date=%s", (d,))
        elif t == "public.ohlc_1d_nse":
            cnt = scalar(conn, f"SELECT COUNT(*) FROM {t} WHERE ts=%s", (d,))
        elif t == "public.ohlc_eod":
            cnt = scalar(conn, f"SELECT COUNT(*) FROM {t} WHERE date=%s", (d,))
        else:
            cnt = scalar(conn, f"SELECT COUNT(*) FROM {t} WHERE trade_date=%s", (d,))

        rows[t] = cnt
        audit(conn, t, None, d, "OK" if cnt > 0 else "NO_DATA")

    return rows


def process_day(conn, d):
    if is_weekend(d):
        print(f"Weekend skipped: {d}")
        return

    nse_rows = source_count(conn, "public.nse_cash_eod", d)
    bse_rows = source_count(conn, "public.bse_cash_eod", d)

    print(f"\nProcessing {d}")
    print(f"NSE rows: {nse_rows}")
    print(f"BSE rows: {bse_rows}")

    if nse_rows == 0 and bse_rows == 0:
        audit(conn, "eod_master_pipeline", None, d, "NO_RAW_DATA")
        return

    if nse_rows > 0:
        rebuild_eq_daily(conn, d)
        rebuild_eq_eod(conn, d)
        rebuild_equity_adjusted_daily(conn, d)
        rebuild_ohlc_1d_nse(conn, d)
        rebuild_vwap_delivery(conn, d)

    rebuild_ohlc_eod(conn, d)

    counts = validate_day(conn, d)

    for k, v in counts.items():
        print(k, v)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--from-date")
    parser.add_argument("--to-date")
    args = parser.parse_args()

    start = parse_date(args.from_date) if args.from_date else today_ist() - timedelta(days=1)
    end = parse_date(args.to_date) if args.to_date else start

    print(f"EOD Pipeline: {start} -> {end}")

    conn = connect()

    try:
        for d in daterange(start, end):
            process_day(conn, d)
    finally:
        conn.close()

    send_telegram(f"EOD pipeline completed: {start} -> {end}")


if __name__ == "__main__":
    main()
