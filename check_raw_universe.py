import pandas as pd

# =========================
# FILE PATH
# =========================
MAP_FILE = "/mnt/d/Trading/upstox_convert_json_csv/instruments_map.csv"
OUTPUT = "/mnt/c/Trading/Config/nse_clean_universe.csv"

# =========================
# LOAD MASTER
# =========================
df = pd.read_csv(MAP_FILE)

print("\n🔹 TOTAL ROWS:", len(df))

# =========================
# BASIC CLEAN
# =========================
df = df[df["trading_symbol"].notna()].copy()
df["trading_symbol"] = df["trading_symbol"].astype(str).str.upper().str.strip()

# =========================
# 🔥 CRITICAL FIX — ONLY NSE
# =========================
df = df[df["instrument_key"].str.startswith("NSE_EQ|")]

print("After NSE filter:", len(df))

# =========================
# REMOVE NUMERIC (BONDS)
# =========================
df = df[~df["trading_symbol"].str.contains(r"\d")]

# =========================
# VALID SYMBOL FORMAT
# =========================
df = df[df["trading_symbol"].str.match(r"^[A-Z]{2,15}$")]

# =========================
# REMOVE NON-EQUITY
# =========================
df = df[
    ~df["trading_symbol"].str.endswith("PP") &
    ~df["trading_symbol"].str.contains("ETF") &
    ~df["trading_symbol"].str.contains("BEES")
]

# =========================
# REMOVE SMALL SYMBOLS
# =========================
df = df[df["trading_symbol"].str.len() >= 3]

# =========================
# UNIQUE
# =========================
df = df.drop_duplicates(subset=["trading_symbol"])

print("\n✅ FINAL NSE STOCK UNIVERSE:", len(df))

print("\nSample:")
print(df["trading_symbol"].head(20).to_list())

# =========================
# SAVE
# =========================
df.to_csv(OUTPUT, index=False)

print("\nSaved to:", OUTPUT)
