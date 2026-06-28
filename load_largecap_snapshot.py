import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

CSV = "/mnt/e/Trading/MyScreen (1).csv"

DB_CONFIG = {
    "dbname": "trading",
    "user": "postgres",
    "host": "/var/run/postgresql",
    "port": 5433
}


def clean_num(x):

    if pd.isna(x):
        return None

    s = str(x).strip()

    if s == "":
        return None

    s = s.replace(",", "")

    try:
        return float(s)
    except:
        return None


def norm_name(name):

    if pd.isna(name):
        return None

    n = str(name).upper()

    for word in [
        " LIMITED",
        " LTD",
        " PRIVATE",
        " PVT",
        "."
    ]:
        n = n.replace(word, "")

    return n.strip()


df = pd.read_csv(CSV)

conn = psycopg2.connect(**DB_CONFIG)

cur = conn.cursor()

rows = []

for _, r in df.iterrows():

    company_name = str(r["Name"]).strip()

    market_cap_cr = clean_num(
        r["Market Cap (Cr.)"]
    )

    pe_ratio = clean_num(
        r["P/E Ratio"]
    )

    fii_holding = clean_num(
        r["FII Holding"]
    )

    volume = clean_num(
        r["Volume"]
    )

    company_name_norm = norm_name(
        company_name
    )

    rows.append(
        (
            company_name,
            market_cap_cr,
            pe_ratio,
            fii_holding,
            volume,
            company_name_norm
        )
    )

print("\nSAMPLE ROWS:")

for r in rows[:5]:
    print(r)

sql = """
INSERT INTO research.largecap_snapshot
(
    company_name,
    market_cap_cr,
    pe_ratio,
    fii_holding,
    volume,
    company_name_norm
)
VALUES
(
    %s,
    %s,
    %s,
    %s,
    %s,
    %s
)

ON CONFLICT(company_name)
DO UPDATE SET

    market_cap_cr     = EXCLUDED.market_cap_cr,
    pe_ratio          = EXCLUDED.pe_ratio,
    fii_holding       = EXCLUDED.fii_holding,
    volume            = EXCLUDED.volume,
    company_name_norm = EXCLUDED.company_name_norm
"""

execute_batch(
    cur,
    sql,
    rows,
    page_size=1000
)

conn.commit()

print(f"\nUPSERTED: {len(rows)}")

cur.close()
conn.close()

print("\nDONE")
