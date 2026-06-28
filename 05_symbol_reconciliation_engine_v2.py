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
    "CORPORATION",
    "CORP",
    "COMPANY",
    "CO",
    "THE",
    "AND",
    "OF"
}

WORD_MAP = {
    "SOLUTIONS": "SOLUTION",
    "SERVICES": "SERVICE",
    "LABORATORIES": "LABORATORY",
    "TECHNOLOGIES": "TECHNOLOGY",
    "INDUSTRIES": "INDUSTRY",
    "PRODUCTS": "PRODUCT",
    "PROJECTS": "PROJECT",
    "BANKING": "BANK"
}


def tokenize_name(txt):

    if txt is None:
        return set()

    txt = str(txt).upper()

    txt = re.sub(r'[^A-Z0-9 ]', ' ', txt)

    tokens = []

    for t in txt.split():

        if t in WORD_MAP:
            t = WORD_MAP[t]

        if t in STOP_WORDS:
            continue

        if len(t) <= 1:
            continue

        tokens.append(t)

    return set(tokens)


def norm_string(tokens):
    return " ".join(sorted(tokens))


def similarity(a, b):

    if not a or not b:
        return 0

    inter = len(a & b)

    return inter / max(len(a), len(b))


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

company_df["tokens"] = company_df["company_name"].apply(tokenize_name)
market_df["tokens"] = market_df["company_name"].apply(tokenize_name)

company_df["norm"] = company_df["tokens"].apply(norm_string)
market_df["norm"] = market_df["tokens"].apply(norm_string)

matches = {}
exact_count = 0
token_count = 0
contains_count = 0

print("PASS 1 : EXACT_NORMALIZED")

market_lookup = {}

for _, r in market_df.iterrows():

    n = r["norm"]

    if n and n not in market_lookup:
        market_lookup[n] = r

for _, r in company_df.iterrows():

    n = r["norm"]

    if n in market_lookup:

        m = market_lookup[n]

        matches[r["symbol"]] = (
            r["symbol"],
            r["company_name"],
            m["company_name"],
            m["market_cap_cr"],
            m["pe_ratio"],
            m["fii_holding"],
            100,
            "EXACT_NORMALIZED"
        )

        exact_count += 1

print("Exact:", exact_count)

print("PASS 2 : TOKEN_MATCH")

for _, c in company_df.iterrows():

    if c["symbol"] in matches:
        continue

    best_score = 0
    best_row = None

    ctokens = c["tokens"]

    for _, m in market_df.iterrows():

        score = similarity(ctokens, m["tokens"])

        if score > best_score:
            best_score = score
            best_row = m

    if best_score >= 0.75:

        matches[c["symbol"]] = (
            c["symbol"],
            c["company_name"],
            best_row["company_name"],
            best_row["market_cap_cr"],
            best_row["pe_ratio"],
            best_row["fii_holding"],
            90,
            "TOKEN_MATCH"
        )

        token_count += 1

print("Token:", token_count)

print("PASS 3 : CONTAINS_MATCH")

for _, c in company_df.iterrows():

    if c["symbol"] in matches:
        continue

    cnorm = c["norm"]

    for _, m in market_df.iterrows():

        mnorm = m["norm"]

        if (
            cnorm in mnorm
            or
            mnorm in cnorm
        ):

            matches[c["symbol"]] = (
                c["symbol"],
                c["company_name"],
                m["company_name"],
                m["market_cap_cr"],
                m["pe_ratio"],
                m["fii_holding"],
                80,
                "CONTAINS_MATCH"
            )

            contains_count += 1
            break

print("Contains:", contains_count)

rows = list(matches.values())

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
    rows,
    page_size=1000
)

conn.commit()

print()
print("================================")
print("RECONCILIATION REPORT")
print("================================")
print("Exact     :", exact_count)
print("Token     :", token_count)
print("Contains  :", contains_count)
print("--------------------------------")
print("Total     :", len(rows))
print("================================")

cur.close()
conn.close()
