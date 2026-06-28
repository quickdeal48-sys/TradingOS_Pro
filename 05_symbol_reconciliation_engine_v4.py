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

REMOVE_WORDS = {
    "LTD",
    "LIMITED",
    "PVT",
    "PRIVATE",
    "CO",
    "COMPANY",
    "CORP",
    "CORPORATION",
    "AND",
    "OF",
    "THE",
    "&"
}

NORMALIZE = {
    "PORTS": "PORT",
    "SERVICES": "SERVICE",
    "SOLUTIONS": "SOLUTION",
    "LABORATORIES": "LABORATORY",
    "TECHNOLOGIES": "TECHNOLOGY",
    "INDUSTRIES": "INDUSTRY",
    "CHEMICALS": "CHEMICAL",
    "PRODUCTS": "PRODUCT",
    "PROJECTS": "PROJECT"
}


def clean_tokens(name):

    if not name:
        return []

    s = str(name).upper()

    s = re.sub(r'[^A-Z0-9 ]', ' ', s)

    toks = []

    for t in s.split():

        if t in REMOVE_WORDS:
            continue

        t = NORMALIZE.get(t, t)

        toks.append(t)

    return toks


def norm_name(name):
    return " ".join(clean_tokens(name))


def score(a, b):

    if not a or not b:
        return 0

    score = 0

    # first token most important
    if a[0] == b[0]:
        score += 50

    # second token
    if len(a) > 1 and len(b) > 1:
        if a[1] == b[1]:
            score += 25

    # third token
    if len(a) > 2 and len(b) > 2:
        if a[2] == b[2]:
            score += 15

    common = len(set(a) & set(b))

    score += common * 5

    return score


conn = psycopg2.connect(**DB_CONFIG)

print("Loading NSE master...")

nse = pd.read_sql("""
SELECT
symbol,
company_name,
isin,
fininstrmid
FROM research.nse_security_master
WHERE series='EQ'
""", conn)

print("NSE:", len(nse))

print("Loading marketcap_all...")

mc = pd.read_sql("""
SELECT
company_name,
market_cap_cr,
pe_ratio,
fii_holding,
volume
FROM research.marketcap_all
""", conn)

print("MarketCap:", len(mc))

nse["tokens"] = nse["company_name"].apply(clean_tokens)
mc["tokens"] = mc["company_name"].apply(clean_tokens)

mc_lookup = {}

for _, r in mc.iterrows():

    key = norm_name(r["company_name"])

    if key:
        mc_lookup[key] = r

rows = []

exact_matches = 0
weighted_matches = 0

for _, n in nse.iterrows():

    symbol = n["symbol"]

    n_tokens = n["tokens"]

    n_norm = norm_name(n["company_name"])

    matched = None

    # PASS 1 exact normalized

    if n_norm in mc_lookup:

        m = mc_lookup[n_norm]

        rows.append((
            symbol,
            n["company_name"],
            m["company_name"],
            m["market_cap_cr"],
            m["pe_ratio"],
            m["fii_holding"],
            100,
            "EXACT_NORMALIZED",
            n["isin"]
        ))

        exact_matches += 1
        continue

    # PASS 2 remove last word

    if len(n_tokens) > 1:

        short1 = " ".join(n_tokens[:-1])

        if short1 in mc_lookup:

            m = mc_lookup[short1]

            rows.append((
                symbol,
                n["company_name"],
                m["company_name"],
                m["market_cap_cr"],
                m["pe_ratio"],
                m["fii_holding"],
                95,
                "DROP_LAST_WORD",
                n["isin"]
            ))

            exact_matches += 1
            continue

    # PASS 3 remove last two words

    if len(n_tokens) > 2:

        short2 = " ".join(n_tokens[:-2])

        if short2 in mc_lookup:

            m = mc_lookup[short2]

            rows.append((
                symbol,
                n["company_name"],
                m["company_name"],
                m["market_cap_cr"],
                m["pe_ratio"],
                m["fii_holding"],
                90,
                "DROP_LAST_TWO",
                n["isin"]
            ))

            exact_matches += 1
            continue

    # PASS 4 weighted scoring

    best_score = 0
    best_row = None

    for _, m in mc.iterrows():

        s = score(n_tokens, m["tokens"])

        if s > best_score:
            best_score = s
            best_row = m

    if best_score >= 80:

        rows.append((
            symbol,
            n["company_name"],
            best_row["company_name"],
            best_row["market_cap_cr"],
            best_row["pe_ratio"],
            best_row["fii_holding"],
            best_score,
            "WEIGHTED_TOKEN",
            n["isin"]
        ))

        weighted_matches += 1

print("Exact:", exact_matches)
print("Weighted:", weighted_matches)

cur = conn.cursor()

cur.execute("TRUNCATE TABLE research.symbol_enrichment_map")

cur.execute("""
ALTER TABLE research.symbol_enrichment_map
ADD COLUMN IF NOT EXISTS isin text
""")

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
match_method,
isin
)
VALUES
(%s,%s,%s,%s,%s,%s,%s,%s,%s)
"""

execute_batch(cur, sql, rows, page_size=1000)

conn.commit()

print()
print("================================")
print("V4 COMPLETE")
print("================================")
print("TOTAL MATCHES:", len(rows))
print("EXACT:", exact_matches)
print("WEIGHTED:", weighted_matches)
print("================================")

cur.close()
conn.close()
