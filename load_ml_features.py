import pandas as pd
import psycopg2
from psycopg2.extras import execute_values

CSV_FILE = "/mnt/d/Trading/exports/ep_ml_features.csv"

DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}

TABLE = "trading_os_pro.ml_features"

print("🚀 Loading ML features...")
print("📂 File:", CSV_FILE)

df = pd.read_csv(CSV_FILE)

df.columns = [c.strip().lower() for c in df.columns]

df["symbol"] = df["symbol"].astype(str).str.upper().str.strip()
df["signal_ts"] = pd.to_datetime(df["signal_ts"], errors="coerce", utc=True)

df = df.dropna(subset=["symbol", "signal_ts"])

numeric_cols = [
    "balance_bars",
    "expansion_ratio",
    "volume_burst",
    "close_position",
    "r_value",
    "balance_bucket",
    "expansion_bucket",
    "hour_ist",
    "label_2r",
    "r_multiple",
]

for col in numeric_cols:
    df[col] = pd.to_numeric(df[col], errors="coerce")

df = df.where(pd.notnull(df), None)

rows = [
    (
        r.symbol,
        r.signal_ts.to_pydatetime(),
        r.balance_bars,
        r.expansion_ratio,
        r.volume_burst,
        r.close_position,
        r.r_value,
        r.balance_bucket,
        r.expansion_bucket,
        r.hour_ist,
        r.label_2r,
        r.r_multiple,
    )
    for r in df.itertuples(index=False)
]

conn = psycopg2.connect(**DB)
cur = conn.cursor()

cur.execute(f"TRUNCATE TABLE {TABLE};")
conn.commit()

sql = f"""
INSERT INTO {TABLE} (
    symbol,
    signal_ts,
    balance_bars,
    expansion_ratio,
    volume_burst,
    close_position,
    r_value,
    balance_bucket,
    expansion_bucket,
    hour_ist,
    label_2r,
    r_multiple
)
VALUES %s
"""

execute_values(cur, sql, rows, page_size=5000)

conn.commit()
cur.close()
conn.close()

print(f"✅ Loaded rows: {len(rows):,}")
print("🎯 ML features loaded successfully")
