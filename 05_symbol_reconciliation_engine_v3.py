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
    "LIMITED","LTD","PRIVATE","PVT",
    "CORPORATION","CORP","COMPANY","CO",
    "THE","AND","OF","INDIA","INDIAN"
}

WORD_MAP = {
    "SOLUTIONS":"SOLUTION",
    "SERVICES":"SERVICE",
    "LABORATORIES":"LABORATORY",
    "TECHNOLOGIES":"TECHNOLOGY",
    "INDUSTRIES":"INDUSTRY",
    "PRODUCTS":"PRODUCT",
    "PROJECTS":"PROJECT",
    "BANKING":"BANK"
}


def tokenize(txt):

    if txt is None:
        return set()

    txt = str(txt).upper()

    txt = re.sub(r"[^A-Z0-9 ]", " ", txt)

    out = []

    for t in txt.split():

        t = WORD_MAP.get(t, t)

        if t in STOP_WORDS:
            continue

        if len(t) <= 1:
            continue

        out.append(t)

    return set(out)


def similarity(a, b):

    if not a or not b:
        return 0

    inter = len(a & b)

    return inter / max(len(a), len(b))


conn = psycopg2.connect(**DB_CONFIG)

print("Loading company_symbol_map_equity...")

company_df = pd.read_sql(
"""
SELECT
symbol,
company_name
FROM research.company_symbol_map_equity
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

print("Loading aliases...")

alias_df = pd.read_sql(
"""
SELECT
symbol,
alias_name
FROM research.company_alias_map
""",
conn
)

company_df["tokens"] = company_df["company_name"].apply(tokenize)
market_df["tokens"] = market_df["company_name"].apply(tokenize)

matches = {}

alias_count = 0
token_count = 0

print("PASS 1 : ALIAS_MATCH")

for _, a in alias_df.iterrows():

    sym = a["symbol"]

    alias_tokens = tokenize(a["alias_name"])

    best_score = 0
    best_row = None

    for _, m in market_df.iterrows():

        score = similarity(alias_tokens, m["tokens"])

        if score > best_score:
            best_score = score
            best_row = m

    if best_row is not None:

        company_name = company_df.loc[
            company_df.symbol == sym,
            "company_name"
        ]

        if len(company_name):

            matches[sym] = (
                sym,
                company_name.iloc[0],
                best_row["company_name"],
                best_row["market_cap_cr"],
                best_row["pe_ratio"],
                best_row["fii_holding"],
                100,
                "ALIAS_MATCH"
            )

            alias_count += 1

print("Alias:", alias_count)

print("PASS 2 : STRICT_TOKEN_MATCH")

for _, c in company_df.iterrows():

    if c["symbol"] in matches:
        continue

    ctokens = c["tokens"]

    if len(ctokens) < 2:
        continue

    best_score = 0
    best_row = None

    for _, m in market_df.iterrows():

        mtokens = m["tokens"]

        inter = len(ctokens & mtokens)

        score = similarity(ctokens, mtokens)

        if inter >= 2 and score > best_score:

            best_score = score
            best_row = m

    if best_row is not None and best_score >= 0.80:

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
(%s,%s,%s,%s,%s,%s,%s,%s)
"""

execute_batch(
    cur,
    sql,
    rows,
    page_size=1000
)

conn.commit()

print()
print("===================================")
print("ALIAS MATCH :", alias_count)
print("TOKEN MATCH :", token_count)
print("-----------------------------------")
print("TOTAL       :", len(rows))
print("===================================")

cur.close()
conn.close()
