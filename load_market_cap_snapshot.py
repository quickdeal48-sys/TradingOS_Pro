import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

CSV = "/mnt/e/Trading/MyScreen (2).csv"

df = pd.read_csv(CSV)

df = df.rename(columns={
    "Name": "company_name",
    "Market Cap (Cr.)": "market_cap_cr",
    "P/E Ratio": "pe_ratio",
    "FII Holding": "fii_holding",
    "Volume": "volume"
})

# Convert numeric columns safely
for c in [
    "market_cap_cr",
    "pe_ratio",
    "fii_holding",
    "volume"
]:

    df[c] = (
        df[c]
        .astype(str)
        .str.replace(",", "", regex=False)
        .str.strip()
    )

    df[c] = pd.to_numeric(
        df[c],
        errors="coerce"
    )

conn = psycopg2.connect(
    dbname="trading",
    user="postgres",
    host="/var/run/postgresql",
    port=5433
)

cur = conn.cursor()

rows = []

for _, r in df.iterrows():

    rows.append((
        str(r["company_name"]).strip(),

        None if pd.isna(r["market_cap_cr"])
        else float(r["market_cap_cr"]),

        None if pd.isna(r["pe_ratio"])
        else float(r["pe_ratio"]),

        None if pd.isna(r["fii_holding"])
        else float(r["fii_holding"]),

        None if pd.isna(r["volume"])
        else float(r["volume"])
    ))

print("\nSAMPLE ROWS:")
for x in rows[:5]:
    print(x)

sql = """
INSERT INTO research.market_cap_snapshot
(
    company_name,
    market_cap_cr,
    pe_ratio,
    fii_holding,
    volume
)
VALUES (%s,%s,%s,%s,%s)

ON CONFLICT(company_name)
DO UPDATE SET

    market_cap_cr = EXCLUDED.market_cap_cr,
    pe_ratio      = EXCLUDED.pe_ratio,
    fii_holding   = EXCLUDED.fii_holding,
    volume        = EXCLUDED.volume,
    snapshot_date = CURRENT_DATE
"""

execute_batch(
    cur,
    sql,
    rows,
    page_size=1000
)

conn.commit()

print("\nUPSERTED:", len(rows))

cur.close()
conn.close()

print("\nDONE")
