import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

DB = {
    "dbname": "trading",
    "user": "postgres",
    "host": "/var/run/postgresql",
    "port": 5433
}

BATCH_SIZE = 1000


def get_conn():
    return psycopg2.connect(**DB)


def setup_table():
    sql = """
    CREATE TABLE IF NOT EXISTS research.symbol_master (

        symbol text PRIMARY KEY,

        instrument_key text,
        exchange text,
        isin text,
        company_name text,

        sector text,
        industry text,
        market_cap_bucket text,

        fo_enabled boolean DEFAULT false,
        etf_flag boolean DEFAULT false,
        sme_flag boolean DEFAULT false,
        invit_reit_flag boolean DEFAULT false,

        yahoo_supported boolean DEFAULT false,
        upstox_supported boolean DEFAULT true,

        active boolean DEFAULT true,

        created_at timestamp DEFAULT now(),
        updated_at timestamp DEFAULT now()
    );

    CREATE INDEX IF NOT EXISTS idx_symbol_master_sector
    ON research.symbol_master(sector);

    CREATE INDEX IF NOT EXISTS idx_symbol_master_active
    ON research.symbol_master(active);

    CREATE INDEX IF NOT EXISTS idx_symbol_master_fo
    ON research.symbol_master(fo_enabled);
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
        conn.commit()


def load_from_universe_master():
    q = """
    SELECT
        symbol,
        instrument_key,
        exchange,
        isin,
        company_name
    FROM research.universe_master
    WHERE active = true
    ORDER BY symbol;
    """

    conn = get_conn()
    df = pd.read_sql(q, conn)
    conn.close()

    return df


def enrich_flags(df):
    df["etf_flag"] = df["symbol"].str.contains(
        "ETF|BEES|NIFTY|BANKBEES|GOLDBEES",
        case=False,
        na=False
    )

    df["invit_reit_flag"] = df["symbol"].str.contains(
        "INVIT|REIT|TRUST",
        case=False,
        na=False
    )

    df["sme_flag"] = False
    df["fo_enabled"] = False

    df["yahoo_supported"] = False
    df["upstox_supported"] = True

    df["sector"] = None
    df["industry"] = None
    df["market_cap_bucket"] = None


    return df


def insert_symbol_master(df):
    rows = list(df[[
        "symbol",
        "instrument_key",
        "exchange",
        "isin",
        "company_name",
        "sector",
        "industry",
        "market_cap_bucket",
        "fo_enabled",
        "etf_flag",
        "sme_flag",
        "invit_reit_flag",
        "yahoo_supported",
        "upstox_supported"
    ]].itertuples(index=False, name=None))

    sql = """
    INSERT INTO research.symbol_master (
        symbol,
        instrument_key,
        exchange,
        isin,
        company_name,
        sector,
        industry,
        market_cap_bucket,
        fo_enabled,
        etf_flag,
        sme_flag,
        invit_reit_flag,
        yahoo_supported,
        upstox_supported
    )
    VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)

    ON CONFLICT(symbol)
    DO UPDATE SET
        instrument_key = EXCLUDED.instrument_key,
        exchange = EXCLUDED.exchange,
        isin = EXCLUDED.isin,
        company_name = EXCLUDED.company_name,
        etf_flag = EXCLUDED.etf_flag,
        sme_flag = EXCLUDED.sme_flag,
        invit_reit_flag = EXCLUDED.invit_reit_flag,
        upstox_supported = EXCLUDED.upstox_supported,
        updated_at = now();
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            execute_batch(cur, sql, rows, page_size=BATCH_SIZE)
        conn.commit()

    return len(rows)


def update_fo_flag():
    sql = """
    UPDATE research.symbol_master sm
    SET fo_enabled = true,
        updated_at = now()
    WHERE EXISTS (
        SELECT 1
        FROM research.fo_eod fo
        WHERE fo.symbol = sm.symbol
        LIMIT 1
    );
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            n = cur.rowcount
        conn.commit()

    return n


def update_yahoo_supported():
    sql = """
    UPDATE research.symbol_master sm
    SET yahoo_supported = true,
        updated_at = now()
    WHERE EXISTS (
        SELECT 1
        FROM research.equity_adj_eod adj
        WHERE adj.symbol = sm.symbol
        LIMIT 1
    );
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            n = cur.rowcount
        conn.commit()

    return n


def sync_back_to_universe_master():
    sql = """
    UPDATE research.universe_master um
    SET
        fo_enabled = sm.fo_enabled,
        active = sm.active,
        updated_at = now()
    FROM research.symbol_master sm
    WHERE um.symbol = sm.symbol;
    """

    with get_conn() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            n = cur.rowcount
        conn.commit()

    return n


def report():
    q = """
    SELECT
        COUNT(*) total_symbols,
        COUNT(*) FILTER (WHERE fo_enabled) fo_symbols,
        COUNT(*) FILTER (WHERE yahoo_supported) yahoo_supported,
        COUNT(*) FILTER (WHERE etf_flag) etf_like,
        COUNT(*) FILTER (WHERE invit_reit_flag) invit_reit_like,
        COUNT(*) FILTER (WHERE active) active_symbols
    FROM research.symbol_master;
    """

    conn = get_conn()
    df = pd.read_sql(q, conn)
    conn.close()

    print("\nSYMBOL MASTER REPORT")
    print(df.to_string(index=False))


def main():
    print("Creating symbol_master table...")
    setup_table()

    print("Loading universe_master...")
    df = load_from_universe_master()

    print("Rows from universe_master:", len(df))

    print("Adding basic flags...")
    df = enrich_flags(df)

    print("Inserting symbol_master...")
    inserted = insert_symbol_master(df)
    print("UPSERTED:", inserted)

    print("Updating FO flag...")
    print("FO UPDATED:", update_fo_flag())

    print("Updating Yahoo support flag...")
    print("YAHOO UPDATED:", update_yahoo_supported())

    print("Syncing back to universe_master...")
    print("SYNCED:", sync_back_to_universe_master())

    report()

    print("\nDONE")


if __name__ == "__main__":
    main()
