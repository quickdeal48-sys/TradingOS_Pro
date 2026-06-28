import pandas as pd

# FILE PATHS
INPUT_FILE = "/mnt/c/Trading/Config/api-scrip-master.csv"
OUTPUT_FILE = "/mnt/c/Trading/Config/dhan_nse_equity_master.csv"

# LOAD
df = pd.read_csv(INPUT_FILE, low_memory=False)

# CLEAN COLUMNS
df.columns = df.columns.str.strip().str.upper()

print("Columns:", df.columns.tolist())
print("Total rows:", len(df))

# =========================
# FILTER NSE EQUITY (FIXED)
# =========================
df_eq = df[
    (df["SEM_EXM_EXCH_ID"].astype(str).str.strip().str.upper() == "NSE") &
    (
        df["SEM_SEGMENT"].astype(str).str.upper().str.contains("EQ", na=False) |
        df["SEM_SERIES"].astype(str).str.upper().str.contains("EQ", na=False)
    )
].copy()

print("Filtered NSE EQ rows:", len(df_eq))

# =========================
# BUILD REQUIRED FIELDS
# =========================
df_eq["security_id"] = df_eq["SEM_SMST_SECURITY_ID"].astype(str).str.strip()
df_eq["symbol"] = df_eq["SEM_TRADING_SYMBOL"].astype(str).str.strip()
df_eq["name"] = df_eq["SM_SYMBOL_NAME"].astype(str).str.strip()

# INSTRUMENT KEY
df_eq["instrument_key"] = "DHAN|" + df_eq["security_id"]

# =========================
# FINAL OUTPUT
# =========================
final_df = df_eq[[
    "instrument_key",
    "security_id",
    "symbol",
    "name"
]].drop_duplicates()

# SAVE
final_df.to_csv(OUTPUT_FILE, index=False)

print("\n✅ DONE")
print("Output:", OUTPUT_FILE)
print("Total NSE Equity stocks:", len(final_df))
print(final_df.head(10))
