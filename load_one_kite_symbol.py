from pathlib import Path
import pandas as pd
import psycopg2

SYMBOL = "21STCENMGM"
ROOT = Path("/mnt/e/Trading/TradingOS_Pro/kite_1m__DATE")

conn = psycopg2.connect(
    host="127.0.0.1",
    port=5433,
    dbname="trading",
    user="postgres",
    password="StrongPass123"
)

for f in sorted((ROOT / SYMBOL).glob("*.csv")):
    print("Loading", f.name)

    df = pd.read_csv(f)

    df["symbol"] = SYMBOL
    df["source_file"] = f.name

    rows = [
        (
            r.symbol,
            r.date,
            float(r.open),
            float(r.high),
            float(r.low),
            float(r.close),
            int(r.volume),
            r.source_file
        )
        for r in df.itertuples(index=False)
    ]

    with conn.cursor() as cur:
        cur.executemany("""
            INSERT INTO kite.ohlc_1m_raw
            (
                symbol,
                ts,
                open,
                high,
                low,
                close,
                volume,
                source_file
            )
            VALUES (%s,%s,%s,%s,%s,%s,%s,%s)
        """, rows)

    conn.commit()

print("DONE")
conn.close()
