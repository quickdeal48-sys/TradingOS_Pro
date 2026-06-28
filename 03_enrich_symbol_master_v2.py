import pandas as pd
import psycopg2

conn = psycopg2.connect(
    dbname="trading",
    user="postgres",
    host="/var/run/postgresql",
    port=5433
)

print("Loading mappings...")

sql = """
SELECT
    c.symbol,
    m.market_cap_cr,
    m.pe_ratio,
    m.fii_holding
FROM research.company_symbol_map c
JOIN research.marketcap_all m
ON c.company_name_norm LIKE '%' || m.company_name_norm || '%'
OR m.company_name_norm LIKE '%' || c.company_name_norm || '%'
"""

df = pd.read_sql(sql, conn)

print("Matches:", len(df))

cur = conn.cursor()

updated = 0

for _, r in df.iterrows():

    mc = r["market_cap_cr"]

    if mc is None:
        continue

    if mc >= 100000:
        bucket = "LARGE"
    elif mc >= 5000:
        bucket = "MID"
    elif mc >= 500:
        bucket = "SMALL"
    else:
        bucket = "MICRO"

    cur.execute(
        """
        UPDATE research.symbol_master
        SET
            market_cap_cr=%s,
            pe_ratio=%s,
            fii_holding=%s,
            market_cap_bucket=%s
        WHERE symbol=%s
        """,
        (
            mc,
            r["pe_ratio"],
            r["fii_holding"],
            bucket,
            r["symbol"]
        )
    )

    updated += 1

conn.commit()

print("UPDATED:", updated)

cur.close()
conn.close()
