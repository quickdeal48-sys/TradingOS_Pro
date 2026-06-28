import pandas as pd
import psycopg2

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123"
}

def get_conn():
    return psycopg2.connect(**DB)

sql = """
SELECT
    DATE(ts) as dt,
    COUNT(*) rows
FROM public.ohlc_intraday
GROUP BY DATE(ts)
ORDER BY dt DESC
LIMIT 10;
"""

conn = get_conn()

df = pd.read_sql(sql, conn)

print(df)

conn.close()
