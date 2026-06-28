import pandas as pd
import psycopg2

CSV_PATH = r"/mnt/d/Trading/Config/dhan_nse_eq_master.csv"

conn = psycopg2.connect(
    host="127.0.0.1",
    port=5433,
    database="trading",
    user="postgres",
    password="StrongPass123"
)

df = pd.read_csv(CSV_PATH)

print("📊 Columns found:", df.columns.tolist())

# =========================
# CLEAN CORRECT COLUMNS
# =========================
df_clean = pd.DataFrame()

# Instrument Key
df_clean["instrument_key"] = "DHAN|" + df["SEM_SMST_SECURITY_ID"].astype(str)

# Symbol
df_clean["symbol"] = df["SEM_TRADING_SYMBOL"].astype(str)

# Name (use correct column)
df_clean["name"] = df["SEM_INSTRUMENT_NAME"].astype(str)

# Remove junk rows
df_clean = df_clean.dropna()
df_clean = df_clean[df_clean["symbol"] != ""]

print("✅ Cleaned rows:", len(df_clean))

# =========================
# INSERT
# =========================
cur = conn.cursor()

for _, row in df_clean.iterrows():
    cur.execute("""
        INSERT INTO trading_os_pro.instrument_master
        (instrument_key, symbol, name)
        VALUES (%s, %s, %s)
        ON CONFLICT (instrument_key) DO NOTHING;
    """, (
        row["instrument_key"],
        row["symbol"],
        row["name"]
    ))

conn.commit()
cur.close()
conn.close()

print("🚀 Instrument master loaded successfully!")
