#!/usr/bin/env python3

import psycopg2
import pandas as pd
from psycopg2.extras import execute_batch

DB = dict(
    dbname="trading",
    user="postgres",
    host="/var/run/postgresql",
    port=5433
)

MATCH_SQL = """
SELECT
    s.symbol,
    m.market_cap_cr,
    m.pe_ratio,
    m.fii_holding,

    CASE
        WHEN m.market_cap_cr >= 50000 THEN 'LARGE'
        WHEN m.market_cap_cr >= 10000 THEN 'MID'
        WHEN m.market_cap_cr >= 1000 THEN 'SMALL'
        ELSE 'MICRO'
    END AS market_cap_bucket

FROM research.symbol_master s
JOIN research.market_cap_snapshot m
ON s.company_name_norm LIKE '%' || m.company_name_norm || '%'
"""

UPDATE_SQL = """
UPDATE research.symbol_master
SET

    market_cap_cr     = %s,
    pe_ratio          = %s,
    fii_holding       = %s,
    market_cap_bucket = %s,
    updated_at        = NOW()

WHERE symbol = %s
"""


def get_conn():
    return psycopg2.connect(**DB)


def load_matches():

    conn = get_conn()

    df = pd.read_sql(
        MATCH_SQL,
        conn
    )

    conn.close()

    return df


def update_symbol_master(df):

    conn = get_conn()
    cur = conn.cursor()

    rows = []

    for _, r in df.iterrows():

        rows.append((
            None if pd.isna(r.market_cap_cr)
            else float(r.market_cap_cr),

            None if pd.isna(r.pe_ratio)
            else float(r.pe_ratio),

            None if pd.isna(r.fii_holding)
            else float(r.fii_holding),

            r.market_cap_bucket,

            r.symbol
        ))

    execute_batch(
        cur,
        UPDATE_SQL,
        rows,
        page_size=1000
    )

    conn.commit()

    updated = len(rows)

    cur.close()
    conn.close()

    return updated


def report():

    conn = get_conn()

    q = """
    SELECT

        COUNT(*) total_symbols,

        COUNT(market_cap_cr) enriched,

        COUNT(*) FILTER
        (
            WHERE market_cap_bucket='LARGE'
        ) large_cap,

        COUNT(*) FILTER
        (
            WHERE market_cap_bucket='MID'
        ) mid_cap,

        COUNT(*) FILTER
        (
            WHERE market_cap_bucket='SMALL'
        ) small_cap,

        COUNT(*) FILTER
        (
            WHERE market_cap_bucket='MICRO'
        ) micro_cap

    FROM research.symbol_master
    """

    df = pd.read_sql(q, conn)

    conn.close()

    print("\nSYMBOL MASTER ENRICHMENT REPORT\n")
    print(df.to_string(index=False))


def main():

    print("Loading matches...")

    df = load_matches()

    print(
        f"Matched rows: {len(df)}"
    )

    print(
        "\nUpdating symbol_master..."
    )

    updated = update_symbol_master(df)

    print(
        f"UPDATED: {updated}"
    )

    report()

    print("\nDONE")


if __name__ == "__main__":
    main()
