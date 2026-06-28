import pandas as pd
from core.db import get_connection

QUERY = """
SELECT
    m.instrument_key,
    o.symbol,
    o.ts,
    o.close,
    o.volume,
    o.vwap
FROM public.ohlc_intraday o
JOIN research.instrument_symbol_map m
  ON o.symbol = m.symbol
WHERE o.interval = '1m'
ORDER BY o.ts DESC
LIMIT 20;
"""

conn = get_connection()
df = pd.read_sql(QUERY, conn)
conn.close()

print(df)
print("Rows:", len(df))
