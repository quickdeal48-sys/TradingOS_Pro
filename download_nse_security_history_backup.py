import time
import io
import pandas as pd
import requests
import psycopg2
from psycopg2.extras import execute_values

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

FROM_DATE = "21-06-2021"
TO_DATE = "21-06-2026"

BASE_URL = "https://www.nseindia.com/api/historicalOR/generateSecurityWiseHistoricalData"

HEADERS = {
    "User-Agent": "Mozilla/5.0",
    "Accept": "text/csv,application/json,text/plain,*/*",
    "Referer": "https://www.nseindia.com/report-detail/eq_security",
}



def clean_num(x):
    if pd.isna(x):
        return None
    return str(x).replace(",", "").strip()


def get_session():
    s = requests.Session()
    s.headers.update(HEADERS)
    s.get("https://www.nseindia.com", timeout=20)
    time.sleep(1)
    return s


def fetch_symbol(session, symbol):
    params = {
        "from": FROM_DATE,
        "to": TO_DATE,
        "symbol": symbol,
        "type": "priceVolumeDeliverable",
        "series": "ALL",
        "csv": "true",
    }

    r = session.get(BASE_URL, params=params, timeout=60)

    if r.status_code != 200:
        print(symbol, "HTTP", r.status_code)
        return pd.DataFrame()

    text = r.text.strip()

    if not text or "Access Denied" in text:
        print(symbol, "NO DATA / BLOCKED")
        return pd.DataFrame()

    df = pd.read_csv(io.StringIO(text))
    df.columns = [c.strip() for c in df.columns]

    #print(symbol, df.shape)
    #print(df.columns.tolist())

    return df


def normalize(df, symbol):

    # Clean weird BOM / rupee encoding / quotes / spaces
    df.columns = [
        str(c)
        .replace("\ufeff", "")
        .replace("ï»¿", "")
        .replace('"', "")
        .replace("â\x82¹", "rs")
        .strip()
        for c in df.columns
    ]

    #print("CLEAN COLUMNS:", df.columns.tolist())

    # KEEP ONLY NORMAL EQUITY SERIES
    if "Series" in df.columns:
        df = df[
            df["Series"].astype(str).str.strip().isin(
                ["EQ", "SM"]
            )
        ].copy()

        #print("EQ ROWS:", len(df))

    col = {c.lower().strip(): c for c in df.columns}

    def pick(*names):
        for n in names:
            key = n.lower().strip()
            if key in col:
                return col[key]
        return None

    date_col = pick("Date")
    open_col = pick("Open Price")
    high_col = pick("High Price")
    low_col = pick("Low Price")
    close_col = pick("Close Price")
    vol_col = pick("Total Traded Quantity")
    turnover_col = pick("Turnover rs")
    trades_col = pick("No. of Trades")
    deliv_qty_col = pick("Deliverable Qty")
    deliv_pct_col = pick("% Dly Qt to Traded Qty")

    required = {
        "date_col": date_col,
        "open_col": open_col,
        "high_col": high_col,
        "low_col": low_col,
        "close_col": close_col,
        "vol_col": vol_col,
        "turnover_col": turnover_col,
        "trades_col": trades_col,
        "deliv_qty_col": deliv_qty_col,
        "deliv_pct_col": deliv_pct_col,
    }

    missing = [k for k, v in required.items() if v is None]
    if missing:
        print("MISSING COLUMNS:", missing)
        return pd.DataFrame()

    #print("DATE SAMPLE:", df[date_col].head(5).tolist())

    out = pd.DataFrame(index=df.index)
    out["symbol"] = symbol

    out["trade_date"] = pd.to_datetime(
        df[date_col].astype(str).str.strip(),
        errors="coerce",
        format="%d-%b-%Y"
    ).dt.date

    #print("PARSED DATE SAMPLE:", out["trade_date"].head(5).tolist())

    out["open_price"] = pd.to_numeric(
        df[open_col].map(clean_num),
        errors="coerce"
    )

    out["high_price"] = pd.to_numeric(
        df[high_col].map(clean_num),
        errors="coerce"
    )

    out["low_price"] = pd.to_numeric(
        df[low_col].map(clean_num),
        errors="coerce"
    )

    out["close_price"] = pd.to_numeric(
        df[close_col].map(clean_num),
        errors="coerce"
    )

    out["traded_qty"] = (
        pd.to_numeric(
            df[vol_col].map(clean_num),
            errors="coerce"
        )
        .fillna(0)
        .astype("int64")
    )

    out["turnover_lacs"] = (
        pd.to_numeric(
            df[turnover_col].map(clean_num),
            errors="coerce"
        ) / 100000
    )

    out["no_of_trades"] = (
        pd.to_numeric(
            df[trades_col].map(clean_num),
            errors="coerce"
        )
        .fillna(0)
        .astype("int64")
    )

    out["deliverable_qty"] = (
        pd.to_numeric(
            df[deliv_qty_col].map(clean_num),
            errors="coerce"
        )
        .fillna(0)
        .astype("int64")
    )

    out["deliverable_pct"] = pd.to_numeric(
        df[deliv_pct_col].map(clean_num),
        errors="coerce"
    )

    #print("ROWS BEFORE DROP:", len(out))

    tmp = out.dropna(
        subset=["symbol", "trade_date", "close_price"]
    )

    #print("ROWS AFTER DROP:", len(tmp))

    out = tmp

    return out


def insert_df(df):

    if df.empty:
        return 0

    conn = psycopg2.connect(**DB)

    cur = conn.cursor()

    rows = list(
        df[
            [
                "symbol",
                "trade_date",
                "open_price",
                "high_price",
                "low_price",
                "close_price",
                "traded_qty",
                "turnover_lacs",
                "no_of_trades",
                "deliverable_qty",
                "deliverable_pct"
            ]
        ].itertuples(index=False, name=None)
    )

    #print("\nFIRST ROW")
    #print(rows[0])

    #print("\nLAST ROW")
    #print(rows[-1])

    sql = """
    INSERT INTO research.nse_security_history
    (
        symbol,
        trade_date,
        open_price,
        high_price,
        low_price,
        close_price,
        traded_qty,
        turnover_lacs,
        no_of_trades,
        deliverable_qty,
        deliverable_pct
    )
    VALUES %s
    ON CONFLICT(symbol, trade_date)
    DO NOTHING
    """

    try:

        execute_values(
            cur,
            sql,
            rows,
            page_size=1000
        )

        conn.commit()

    except Exception as e:

        print("\nINSERT ERROR")
        print(e)

        conn.rollback()

        cur.close()
        conn.close()

        return 0

    cur.close()
    conn.close()

    return len(rows)

def get_symbols():

    conn = psycopg2.connect(**DB)

    q = """
    SELECT symbol
    FROM research.eod_backfill_queue_phase2
    ORDER BY symbol
    """

    df = pd.read_sql(q, conn)

    conn.close()

    return df["symbol"].tolist()



def main():

    session = get_session()

    total = 0

    failed_symbols = []



    symbols = get_symbols()

    for i, symbol in enumerate(symbols, 1):

        print(f"\n[{i}/{len(symbols)}] FETCHING: {symbol}")

        raw = fetch_symbol(session, symbol)

        if raw.empty:

            print(f"NO DATA RETURNED: {symbol}")

            failed_symbols.append(symbol)

            continue

        norm = normalize(raw, symbol)

        if len(norm) == 0:

            print(f"NO EQ DATA: {symbol}")

            failed_symbols.append(symbol)

            continue

        print(f"{symbol}: {len(norm)} rows")

        inserted = insert_df(norm)

        print("INSERTED:", inserted)

        total += inserted

        time.sleep(0.8)

    print("\nDONE")
    print("TOTAL:", total)

    pd.DataFrame(
        {"symbol": failed_symbols}
    ).to_csv(
        "failed_symbols.csv",
        index=False
    )

    print(
        f"FAILED SYMBOLS SAVED: {len(failed_symbols)}"
    )


if __name__ == "__main__":
    main()

