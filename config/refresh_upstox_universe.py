# refresh_upstox_universe.py

import pandas as pd
from pathlib import Path

MASTER_URL = "https://assets.upstox.com/market-quote/instruments/exchange/NSE.json.gz"

OLD_UNIVERSE = Path("/mnt/e/Trading/Config/nse_cash_equity_only.csv")
NEW_UNIVERSE = Path("/mnt/e/Trading/Config/nse_cash_equity_only_refreshed.csv")


def load_old_symbols():
    df = pd.read_csv(OLD_UNIVERSE)
    df.columns = [c.strip().lower() for c in df.columns]

    symbol_col = None
    for c in ["trading_symbol", "symbol", "tradingsymbol"]:
        if c in df.columns:
            symbol_col = c
            break

    if symbol_col is None:
        raise RuntimeError("No symbol column found")

    df[symbol_col] = df[symbol_col].astype(str).str.strip().str.upper()

    return df[symbol_col].drop_duplicates().tolist()


def load_upstox_master():
    df = pd.read_json(MASTER_URL, compression="gzip")

    df = df.copy()

    df["trading_symbol"] = df["trading_symbol"].astype(str).str.strip().str.upper()

    df = df[df["segment"] == "NSE_EQ"]

    return df


def main():
    print("Loading old universe...")
    old_symbols = load_old_symbols()
    print("Tracked symbols:", len(old_symbols))

    print("Loading Upstox master...")
    master = load_upstox_master()
    print("Master NSE_EQ rows:", len(master))

    refreshed = master[master["trading_symbol"].isin(old_symbols)].copy()

    refreshed = refreshed[[
        "instrument_key",
        "trading_symbol",
        "isin",
        "name",
        "exchange",
        "segment"
    ]]

    refreshed = refreshed.sort_values("trading_symbol")

    refreshed.to_csv(NEW_UNIVERSE, index=False)

    found = len(refreshed)
    missing = len(old_symbols) - found

    print("=" * 70)
    print("REFRESH COMPLETE")
    print("Matched:", found)
    print("Missing:", missing)
    print("Saved:", NEW_UNIVERSE)

    if missing > 0:
        found_syms = set(refreshed["trading_symbol"])
        missing_syms = sorted(set(old_symbols) - found_syms)

        print("\nMissing symbols:")
        for s in missing_syms[:100]:
            print(s)


if __name__ == "__main__":
    main()
