import pandas as pd
import re

# =========================
# FILE PATHS
# =========================
INPUT_FILE = "/mnt/c/Trading/Config/api-scrip-master.csv"
BASE_PATH = "/mnt/c/Trading/Config/"

# =========================
# LOAD DATA
# =========================
df = pd.read_csv(INPUT_FILE, low_memory=False)
df.columns = df.columns.str.strip().str.upper()

print("Total rows loaded:", len(df))

# =========================
# FILTER NSE EQUITY
# =========================
df = df[
    (df["SEM_EXM_EXCH_ID"].astype(str).str.strip().str.upper() == "NSE") &
    (
        df["SEM_SEGMENT"].astype(str).str.upper().str.contains("EQ", na=False) |
        df["SEM_SERIES"].astype(str).str.upper().str.contains("EQ", na=False)
    )
].copy()

print("After NSE EQ filter:", len(df))

# =========================
# CLEAN SYMBOL FUNCTION
# =========================
def clean_symbol(sym):
    sym = str(sym).upper().strip()
    sym = re.sub(r'[^A-Z0-9]', '', sym)  # remove &, -, spaces etc.
    return sym

# =========================
# BUILD BASE FIELDS
# =========================
df["security_id"] = df["SEM_SMST_SECURITY_ID"].astype(str).str.strip()
df["symbol"] = df["SEM_TRADING_SYMBOL"].apply(clean_symbol)
df["name"] = df["SM_SYMBOL_NAME"].astype(str).str.strip()
df["instrument_key"] = "DHAN|" + df["security_id"]

# =========================
# REMOVE BAD SYMBOLS
# =========================
df = df[df["symbol"].str.len() >= 3]

# =========================
# CLASSIFICATION
# =========================
def classify(row):
    sym = row["symbol"]

    if any(x in sym for x in [
        "ETF", "BEES", "NIFTY", "SENSEX",
        "GOLD", "SILVER", "LIQUID", "BANKETF"
    ]):
        return "ETF"

    if "SME" in sym:
        return "SME"

    return "EQUITY"

df["instrument_type"] = df.apply(classify, axis=1)

# =========================
# QUALITY TAG
# =========================
def quality_tag(sym):
    if len(sym) > 12:
        return "LOW"
    if any(x in sym for x in ["BZ", "XT", "SM"]):
        return "LOW"
    return "HIGH"

df["quality"] = df["symbol"].apply(quality_tag)

# =========================
# REMOVE JUNK
# =========================
df = df[~df["symbol"].str.contains("TEST|DUMMY|DEMO", case=False, na=False)]

# =========================
# FINAL MASTER
# =========================
master = df[[
    "instrument_key",
    "security_id",
    "symbol",
    "name",
    "instrument_type",
    "quality"
]].drop_duplicates()

# REMOVE DUPLICATE SYMBOLS
master = master.sort_values("instrument_key").drop_duplicates(subset=["symbol"])

# =========================
# SPLIT UNIVERSE
# =========================
equity = master[
    (master["instrument_type"] == "EQUITY") &
    (master["quality"] == "HIGH")
]

etf = master[master["instrument_type"] == "ETF"]
sme = master[master["instrument_type"] == "SME"]

# =========================
# SAVE FILES
# =========================
master.to_csv(BASE_PATH + "master_universe.csv", index=False)
equity.to_csv(BASE_PATH + "equity_universe.csv", index=False)
etf.to_csv(BASE_PATH + "etf_universe.csv", index=False)
sme.to_csv(BASE_PATH + "sme_universe.csv", index=False)

# =========================
# SUMMARY
# =========================
print("\n✅ DONE — CLEAN PRO UNIVERSE READY\n")

print("MASTER:", len(master))
print("EQUITY (tradable):", len(equity))
print("ETF:", len(etf))
print("SME:", len(sme))

print("\nSample:")
print(master.head(10))
