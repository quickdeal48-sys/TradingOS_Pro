import pandas as pd
from pathlib import Path

MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"

UNIVERSE = Path("/mnt/e/Trading/Config/nse_cash_equity_only.csv")
BACKUP = Path("/mnt/e/Trading/Config/nse_cash_equity_only_before_patch.csv")


def normalize(x):
    return str(x).strip().upper()


print("Loading current universe...")
df = pd.read_csv(UNIVERSE)

df.columns = [c.strip().lower() for c in df.columns]

if "trading_symbol" in df.columns:
    symbol_col = "trading_symbol"
elif "symbol" in df.columns:
    symbol_col = "symbol"
else:
    raise RuntimeError("No trading_symbol/symbol column found")

df[symbol_col] = df[symbol_col].apply(normalize)

if "instrument_key" not in df.columns:
    raise RuntimeError("instrument_key column missing")

print("Universe rows:", len(df))

print("Loading Upstox master...")
master = pd.read_json(MASTER_URL, compression="gzip")

master["trading_symbol"] = master["trading_symbol"].apply(normalize)

master = master[master["segment"] == "NSE_EQ"].copy()

# remove duplicate symbols, keep latest row
master = master.drop_duplicates(subset=["trading_symbol"], keep="last")

master_map = master.set_index("trading_symbol")

print("Master rows after dedupe:", len(master_map))

print("Backing up universe...")
df.to_csv(BACKUP, index=False)

updated = 0
missing = []

for idx in df.index:
    sym = df.at[idx, symbol_col]

    if sym not in master_map.index:
        missing.append(sym)
        continue

    new_key = str(master_map.at[sym, "instrument_key"])
    new_isin = str(master_map.at[sym, "isin"])

    old_key = str(df.at[idx, "instrument_key"])

    if old_key != new_key:
        df.at[idx, "instrument_key"] = new_key

        if "isin" in df.columns:
            df.at[idx, "isin"] = new_isin

        updated += 1

print("=" * 70)
print("Updated stale keys:", updated)
print("Missing symbols:", len(missing))

if missing:
    print("Sample missing:")
    for x in missing[:50]:
        print(x)

df.to_csv(UNIVERSE, index=False)

print("Patched universe saved:", UNIVERSE)
print("Backup saved:", BACKUP)
