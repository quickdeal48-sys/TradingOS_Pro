import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

CSV_FILE = "/mnt/e/Trading/NSE_CM_security_07102025.csv"

DB_CONFIG = {
    "dbname": "trading",
    "user": "postgres",
    "host": "/var/run/postgresql",
    "port": 5433
}

print("Loading CSV...")

df = pd.read_csv(CSV_FILE)

print("Rows:", len(df))

df = df.rename(columns={
    "FinInstrmId": "fininstrmid",
    "TckrSymb": "symbol",
    "FinInstrmNm": "company_name",
    "ISIN": "isin",
    "SctySrs": "series"
})

rows = []

for _, r in df.iterrows():
    rows.append(
        (
            int(r["fininstrmid"]) if pd.notna(r["fininstrmid"]) else None,
            str(r["symbol"]).strip(),
            str(r["company_name"]).strip(),
            str(r["isin"]).strip(),
            str(r["series"]).strip()
        )
    )

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()

sql = """
INSERT INTO research.nse_security_master
(
    fininstrmid,
    symbol,
    company_name,
    isin,
    series
)
VALUES
(%s,%s,%s,%s,%s)
ON CONFLICT(symbol)
DO UPDATE SET
    fininstrmid = EXCLUDED.fininstrmid,
    company_name = EXCLUDED.company_name,
    isin = EXCLUDED.isin,
    series = EXCLUDED.series
"""

execute_batch(cur, sql, rows, page_size=1000)

conn.commit()

print("UPSERTED:", len(rows))

cur.close()
conn.close()

print("DONE")
