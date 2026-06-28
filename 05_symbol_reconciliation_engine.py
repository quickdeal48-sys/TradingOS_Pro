import re
import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

DB_CONFIG = {
    "dbname": "trading",
    "user": "postgres",
    "host": "/var/run/postgresql",
    "port": 5433
}

STOP_WORDS = {
    "LIMITED",
    "LTD",
    "PRIVATE",
    "PVT",
    "INDIA",
    "INDIAN",
    "INDUSTRIES",
    "INDUSTRY",
    "TECHNOLOGY",
    "TECHNOLOGIES",
    "LABORATORY",
    "LABORATORIES",
    "SERVICES",
    "SERVICE",
    "FINANCE",
    "FINANCIAL",
    "BANK",
    "CORPORATION",
    "CORP",
    "COMPANY",
    "CO",
    "THE",
    "AND"
}


def normalize_name(txt):

    if txt is None:
        return ""

    txt = str(txt).upper()

    txt = re.sub(r'[^A-Z0-9 ]', ' ', txt)

    parts = []

    for p in txt.split():

        if p not in STOP_WORDS:
            parts.append(p)

    return " ".join(parts)


conn = psycopg2.connect(**DB_CONFIG)

print("Loading company_symbol_map...")

company_df = pd.read_sql(
    """
    SELECT
        symbol,
        company_name
    FROM research.company_symbol_map
    """,
    conn
)

print("Rows:", len(company_df))

print("Loading marketcap_all...")

market_df = pd.read_sql(
    """
    SELECT
        company_name,
        market_cap_cr,
        pe_ratio,
        fii_holding
    FROM research.marketcap_all
    """,
    conn
)

print("Rows:", len(market_df))

company_df["norm"] = company_df["company_name"].apply(
    normalize_name
)

market_df["norm"] = market_df["company_name"].apply(
    normalize_name
)

print("Building market lookup...")

market_lookup = {}

for _, r in market_df.iterrows():

    n = r["norm"]

    if not n:
        continue

    if n not in market_lookup:

        market_lookup[n] = {
            "company_name": r["company_name"],
            "market_cap_cr": r["market_cap_cr"],
            "pe_ratio": r["pe_ratio"],
            "fii_holding": r["fii_holding"]
        }

matches = []

exact_count = 0

for _, r in company_df.iterrows():

    n = r["norm"]

    if n in market_lookup:

        m = market_lookup[n]

        matches.append(
            (
                r["symbol"],
                r["company_name"],
                m["company_name"],
                m["market_cap_cr"],
                m["pe_ratio"],
                m["fii_holding"],
                100,
                "EXACT_NORMALIZED"
            )
        )

        exact_count += 1

print("Exact normalized matches:", exact_count)

cur = conn.cursor()

cur.execute(
    """
    TRUNCATE TABLE research.symbol_enrichment_map
    """
)

sql = """
INSERT INTO research.symbol_enrichment_map
(
    symbol,
    company_name,
    matched_company,
    market_cap_cr,
    pe_ratio,
    fii_holding,
    confidence_score,
    match_method
)
VALUES
(
    %s,%s,%s,%s,%s,%s,%s,%s
)
ON CONFLICT(symbol)
DO UPDATE SET

    company_name = EXCLUDED.company_name,
    matched_company = EXCLUDED.matched_company,
    market_cap_cr = EXCLUDED.market_cap_cr,
    pe_ratio = EXCLUDED.pe_ratio,
    fii_holding = EXCLUDED.fii_holding,
    confidence_score = EXCLUDED.confidence_score,
    match_method = EXCLUDED.match_method,
    updated_at = now()
"""

execute_batch(
    cur,
    sql,
    matches,
    page_size=1000
)

conn.commit()

print()
print("================================")
print("RECONCILIATION REPORT")
print("================================")
print("company_symbol_map :", len(company_df))
print("marketcap_all      :", len(market_df))
print("matches            :", len(matches))
print("exact_normalized   :", exact_count)
print("================================")

cur.close()
conn.close()
