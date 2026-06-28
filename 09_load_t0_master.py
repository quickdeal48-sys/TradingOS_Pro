import pandas as pd
import psycopg2

DB_CONFIG = {
    "dbname": "trading",
    "user": "postgres",
    "host": "/var/run/postgresql",
    "port": 5433
}


FILE = "/mnt/e/Eligible_T0_Securities_4.xlsx"

df = pd.read_excel(
    FILE,
    sheet_name="T0 Securities",
    header=2
)

df.columns = [
    "sr_no",
    "symbol",
    "series",
    "company_name",
    "effective_date"
]

df = df.dropna(subset=["symbol"])

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()

cur.execute("TRUNCATE TABLE research.t0_master;")

rows = []

for _, r in df.iterrows():

    rows.append(
        (
            str(r["symbol"]).strip(),
            str(r["company_name"]).strip(),
            str(r["series"]).strip(),
            str(r["effective_date"]).strip(),
            "NSE_T0"
        )
    )

cur.executemany(
    """
    INSERT INTO research.t0_master
    (
        symbol,
        company_name,
        series,
        effective_date,
        source
    )
    VALUES (%s,%s,%s,%s,%s)
    """,
    rows
)

conn.commit()

print(f"Loaded {len(rows)} T0 securities")

cur.close()
conn.close()
