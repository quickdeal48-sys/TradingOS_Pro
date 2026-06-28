# -*- coding: utf-8 -*-

import os
import glob
import argparse
from datetime import datetime

import pandas as pd
import psycopg2
from psycopg2.extras import execute_values


DB_DSN = os.getenv(
    "DB_DSN",
    "dbname=trading user=postgres host=127.0.0.1 port=5433"
)

ARCHIVE_ROOT = "/mnt/e/Trading/TradingOS_Pro/Samco_Extracted/csv"


def parse_date(x):
    return pd.to_datetime(x, errors="coerce").date()


def num(x):
    if pd.isna(x):
        return None
    try:
        return float(x)
    except Exception:
        return None


def intnum(x):
    if pd.isna(x):
        return None
    try:
        return int(float(x))
    except Exception:
        return None


def text(x):
    if pd.isna(x):
        return None
    return str(x).strip()


def connect():
    return psycopg2.connect(DB_DSN)


def find_files(base_dir):
    patterns = [
        "**/BhavCopy_NSE_CM_*.csv",
        "**/BhavCopy_NSE_FO_*.csv",
        "**/*BSE_UDIFF*.csv",
    ]

    files = []
    for p in patterns:
        files.extend(glob.glob(os.path.join(base_dir, p), recursive=True))

    return sorted(set(files))


def detect_kind(path):
    name = os.path.basename(path).upper()

    if "BHAVCOPY_NSE_CM" in name:
        return "NSE_CM"

    if "BHAVCOPY_NSE_FO" in name:
        return "NSE_FO"

    if "BSE_UDIFF" in name or "BHAVCOPY_BSE_CM" in name:
        return "BSE_CM"

    return None


def read_udiff(path):
    df = pd.read_csv(path)
    df.columns = [c.strip() for c in df.columns]
    return df


def load_nse_cm(conn, path):
    df = read_udiff(path)

    rows = []

    for r in df.itertuples(index=False):
        row = r._asdict()

        fin_type = text(row.get("FinInstrmTp"))
        symbol = text(row.get("TckrSymb"))
        series = text(row.get("SctySrs"))

        # Keep only actual cash security rows
        if not symbol:
            continue

        if not series:
            continue

        if fin_type and fin_type.upper() not in ("EQUITY", "STK"):
            continue

        trade_date = parse_date(row.get("TradDt"))
        rows.append((
            symbol,
            series,
            text(row.get("ISIN")),
            trade_date,
            num(row.get("OpnPric")),
            num(row.get("HghPric")),
            num(row.get("LwPric")),
            num(row.get("ClsPric")),
            num(row.get("LastPric")),
            num(row.get("PrvsClsgPric")),
            intnum(row.get("TtlTradgVol")),
            num(row.get("TtlTrfVal")),
            intnum(row.get("TtlNbOfTxsExctd")),
            "NSE",
        ))

    if not rows:
        return 0

    sql = """
        INSERT INTO public.nse_cash_eod
        (
            symbol,
            series,
            isin,
            trade_date,
            open,
            high,
            low,
            close,
            last,
            prevclose,
            volume,
            turnover,
            total_trades,
            exchange
        )
        VALUES %s
        ON CONFLICT (symbol, trade_date, series)
        DO UPDATE SET
            isin = EXCLUDED.isin,
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            last = EXCLUDED.last,
            prevclose = EXCLUDED.prevclose,
            volume = EXCLUDED.volume,
            turnover = EXCLUDED.turnover,
            total_trades = EXCLUDED.total_trades,
            exchange = EXCLUDED.exchange,
            loaded_at = NOW()
    """

    with conn.cursor() as cur:
        execute_values(cur, sql, rows, page_size=5000)

    conn.commit()
    return len(rows)


def normalize_fo_instrument(fin_type):
    ft = (fin_type or "").strip().upper()

    if ft in ("STF", "FUTSTK"):
        return "FUTSTK"

    if ft in ("IDO", "OPTIDX"):
        return "OPTIDX"

    if ft in ("STO", "OPTSTK"):
        return "OPTSTK"

    if ft in ("IDF", "FUTIDX"):
        return "FUTIDX"

    return ft


def normalize_option(opt):
    opt = (opt or "").strip().upper()

    if opt in ("CE", "PE"):
        return opt

    if opt in ("XX", "", "NAN", "NA"):
        return "XX"

    return opt


def load_nse_fo(conn, path):
    df = read_udiff(path)

    rows = []

    for r in df.itertuples(index=False):
        row = r._asdict()

        symbol = text(row.get("TckrSymb"))
        fin_type = normalize_fo_instrument(text(row.get("FinInstrmTp")))

        if not symbol:
            continue

        trade_date = parse_date(row.get("TradDt"))
        expiry = parse_date(row.get("XpryDt"))

        strike = num(row.get("StrkPric"))
        if strike is None:
            strike = 0.0

        option_typ = normalize_option(text(row.get("OptnTp")))

        rows.append((
            fin_type,
            symbol,
            expiry,
            strike,
            option_typ,
            trade_date,
            num(row.get("OpnPric")),
            num(row.get("HghPric")),
            num(row.get("LwPric")),
            num(row.get("ClsPric")),
            num(row.get("SttlmPric")),
            intnum(row.get("TtlTradgVol")),
            num(row.get("TtlTrfVal")),
            intnum(row.get("OpnIntrst")),
            intnum(row.get("ChngInOpnIntrst")),
            "NSEFO",
        ))

    if not rows:
        return 0

    sql = """
        INSERT INTO public.nse_fo_eod
        (
            instrument,
            symbol,
            expiry_dt,
            strike_pr,
            option_typ,
            trade_date,
            open,
            high,
            low,
            close,
            settle_pr,
            contracts,
            val_inlakh,
            open_int,
            chg_in_oi,
            exchange
        )
        VALUES %s
        ON CONFLICT
        (
            instrument,
            symbol,
            expiry_dt,
            strike_pr,
            option_typ,
            trade_date
        )
        DO UPDATE SET
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            settle_pr = EXCLUDED.settle_pr,
            contracts = EXCLUDED.contracts,
            val_inlakh = EXCLUDED.val_inlakh,
            open_int = EXCLUDED.open_int,
            chg_in_oi = EXCLUDED.chg_in_oi,
            exchange = EXCLUDED.exchange,
            loaded_at = NOW()
    """

    with conn.cursor() as cur:
        execute_values(cur, sql, rows, page_size=5000)

    conn.commit()
    return len(rows)


def load_bse_cm(conn, path):
    df = read_udiff(path)

    rows = []

    for r in df.itertuples(index=False):
        row = r._asdict()

        sc_code = intnum(row.get("FinInstrmId"))
        if sc_code is None:
            continue

        trade_date = parse_date(row.get("TradDt"))

        rows.append((
            sc_code,
            text(row.get("TckrSymb")) or text(row.get("FinInstrmNm")),
            text(row.get("SctySrs")),
            text(row.get("FinInstrmTp")),
            trade_date,
            num(row.get("OpnPric")),
            num(row.get("HghPric")),
            num(row.get("LwPric")),
            num(row.get("ClsPric")),
            num(row.get("LastPric")),
            num(row.get("PrvsClsgPric")),
            intnum(row.get("TtlNbOfTxsExctd")),
            intnum(row.get("TtlTradgVol")),
            num(row.get("TtlTrfVal")),
            None,
            "BSE",
        ))

    if not rows:
        return 0

    sql = """
        INSERT INTO public.bse_cash_eod
        (
            sc_code,
            sc_name,
            sc_group,
            sc_type,
            trade_date,
            open,
            high,
            low,
            close,
            last,
            prevclose,
            no_trades,
            no_of_shrs,
            net_turnov,
            tdcloindi,
            exchange
        )
        VALUES %s
        ON CONFLICT (sc_code, trade_date)
        DO UPDATE SET
            sc_name = EXCLUDED.sc_name,
            sc_group = EXCLUDED.sc_group,
            sc_type = EXCLUDED.sc_type,
            open = EXCLUDED.open,
            high = EXCLUDED.high,
            low = EXCLUDED.low,
            close = EXCLUDED.close,
            last = EXCLUDED.last,
            prevclose = EXCLUDED.prevclose,
            no_trades = EXCLUDED.no_trades,
            no_of_shrs = EXCLUDED.no_of_shrs,
            net_turnov = EXCLUDED.net_turnov,
            tdcloindi = EXCLUDED.tdcloindi,
            exchange = EXCLUDED.exchange,
            loaded_at = NOW()
    """

    with conn.cursor() as cur:
        execute_values(cur, sql, rows, page_size=5000)

    conn.commit()
    return len(rows)


def load_file(conn, path):
    kind = detect_kind(path)

    if kind == "NSE_CM":
        n = load_nse_cm(conn, path)
    elif kind == "NSE_FO":
        n = load_nse_fo(conn, path)
    elif kind == "BSE_CM":
        n = load_bse_cm(conn, path)
    else:
        print(f"⏭️ Unknown file skipped: {path}")
        return 0

    print(f"✅ {kind}: {os.path.basename(path)} rows={n}")
    return n


def main():
    p = argparse.ArgumentParser()
    p.add_argument(
        "--base-dir",
        default=ARCHIVE_ROOT
    )
    p.add_argument(
        "--only-dir",
        default=None,
        help="Specific downloaded folder to process"
    )

    args = p.parse_args()

    base = args.only_dir or args.base_dir

    files = find_files(base)

    print(f"📂 UDIFF files found: {len(files)}")
    print(f"📁 Base: {base}")

    conn = connect()

    total = 0

    try:
        for f in files:
            total += load_file(conn, f)
    finally:
        conn.close()

    print(f"✅ Total loaded/upserted rows: {total}")


if __name__ == "__main__":
    main()
