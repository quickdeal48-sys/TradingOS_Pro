import pandas as pd
import requests
import json
import time

# =========================
# CONFIG
# =========================
TOKEN_PATH = "/mnt/c/Users/user/UpstoxToken/token.json"
INPUT_FILE = "/mnt/c/Trading/Config/equity_universe.csv"
OUTPUT_FILE = "/mnt/c/Trading/Config/smart_400_universe.csv"

# =========================
# LOAD TOKEN
# =========================
with open(TOKEN_PATH, "r") as f:
    token_data = json.load(f)

ACCESS_TOKEN = token_data["access_token"]

HEADERS = {
    "Authorization": f"Bearer {ACCESS_TOKEN}",
    "Accept": "application/json"
}

# =========================
# LOAD DATA
# =========================
df = pd.read_csv(INPUT_FILE)
df["instrument_key"] = df["instrument_key"].astype(str).str.strip()

instrument_keys = df["instrument_key"].tolist()

print("Total stocks:", len(instrument_keys))

# =========================
# FETCH FUNCTION
# =========================
def fetch_ltp(keys):
    url = "https://api.upstox.com/v2/market-quote/ltp"
    params = {"instrument_key": ",".join(keys)}

    try:
        res = requests.get(url, headers=HEADERS, params=params, timeout=10)
        return res.json().get("data", {})
    except Exception as e:
        print("API Error:", e)
        return {}

# =========================
# PROCESS DATA
# =========================
all_data = []
chunk_size = 100

for i in range(0, len(instrument_keys), chunk_size):
    chunk = instrument_keys[i:i+chunk_size]

    print(f"Fetching {i} to {i+len(chunk)}")

    data = fetch_ltp(chunk)

    if not data:
        continue

    for key, val in data.items():

        if "|" not in key:
            continue

        ltp = val.get("last_price", 0)
        close = val.get("close", 0)
        volume = val.get("volume", 0)

        if close > 0:
            pct_change = ((ltp - close) / close) * 100
        else:
            pct_change = 0

        score = (pct_change * 0.6) + (volume / 1_000_000 * 0.4)

        all_data.append({
            "instrument_key": key.strip(),
            "ltp": ltp,
            "close": close,
            "volume": volume,
            "pct_change": pct_change,
            "score": score
        })

    time.sleep(0.5)

# =========================
# FINAL DATAFRAME
# =========================
rank_df = pd.DataFrame(all_data)

if rank_df.empty:
    raise ValueError("❌ No data fetched. Check token/API")

rank_df["instrument_key"] = rank_df["instrument_key"].astype(str).str.strip()
df["instrument_key"] = df["instrument_key"].astype(str).str.strip()

rank_df = rank_df.merge(df, on="instrument_key", how="left")

# =========================
# SORT + TOP 400
# =========================
rank_df = rank_df.sort_values("score", ascending=False)

top_400 = rank_df.head(400)

# =========================
# SAVE
# =========================
top_400.to_csv(OUTPUT_FILE, index=False)

print("\n✅ SMART 400 UNIVERSE CREATED")
print("Saved at:", OUTPUT_FILE)
print(top_400.head(10))
