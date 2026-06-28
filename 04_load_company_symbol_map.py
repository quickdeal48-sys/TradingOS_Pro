import pandas as pd
import psycopg2
from psycopg2.extras import execute_batch

CSV = "/mnt/e/Trading/Config/equity_universe.csv"

df = pd.read_csv(CSV)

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
        str(r["symbol"]).strip().upper(),
        str(r["name"]).strip().upper(),
        str(r["instrument_key"]).strip(),
        int(r["security_id"]),
        str(r["quality"]).strip()
    ))

sql = """
INSERT INTO research.company_symbol_map
(
    symbol,
    company_name,
    instrument_key,
    security_id,
    quality
)
VALUES (%s,%s,%s,%s,%s)

ON CONFLICT(symbol)
DO UPDATE SET

    company_name   = EXCLUDED.company_name,
    instrument_key = EXCLUDED.instrument_key,
    security_id    = EXCLUDED.security_id,
    quality        = EXCLUDED.quality
"""

execute_batch(cur, sql, rows, page_size=1000)

conn.commit()

print("UPSERTED:", len(rows))

cur.close()
conn.close()
