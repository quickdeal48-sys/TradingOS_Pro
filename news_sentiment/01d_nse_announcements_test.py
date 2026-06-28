import requests
import pandas as pd

session = requests.Session()

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0 Safari/537.36"
    ),
    "Accept": "application/json,text/plain,*/*",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/"
}

# Establish cookies
session.get(
    "https://www.nseindia.com",
    headers=headers,
    timeout=30
)

url = (
    "https://www.nseindia.com/api/"
    "corporate-announcements"
    "?index=equities"
)

r = session.get(
    url,
    headers=headers,
    timeout=30
)

print("Status:", r.status_code)

data = r.json()

print("Records:", len(data))

if len(data) > 0:
    print("\nFirst Record:\n")
    print(data[0])

df = pd.DataFrame(data)

print("\nColumns:")
print(df.columns.tolist())

df.to_csv(
    "nse_announcements.csv",
    index=False
)

print(
    f"\nSaved {len(df)} announcements "
    "to nse_announcements.csv"
)
