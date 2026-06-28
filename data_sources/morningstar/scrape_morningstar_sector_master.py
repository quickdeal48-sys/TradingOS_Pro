import re
import time
import string
import requests
import pandas as pd
from bs4 import BeautifulSoup

BASE_URL = "https://www.morningstar.in/equities/{letter}.aspx"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

LETTERS = list(string.ascii_uppercase) + ["1"]

rows = []

def extract_rows(html):
    soup = BeautifulSoup(html, "html.parser")
    text = soup.get_text(" ", strip=True)

    pattern = re.compile(
        r"(?P<name>.+?)\s+ISIN\s*:\s*(?P<isin>[A-Z0-9]+)\s+"
        r"Symbol\s*:\s*(?P<symbol>[A-Z0-9&\-]+)\s+"
        r"Exchange\s*:\s*(?P<exchange>BSE|NSE)\s+"
        r"Sector\s*:\s*(?P<sector>.+?)\s+"
        r"Last Price\s*:\s*(?P<last_price>[0-9.,]+)",
        re.I
    )

    for m in pattern.finditer(text):
        d = m.groupdict()
        rows.append({
            "company_name": d["name"].strip(),
            "isin": d["isin"].strip(),
            "symbol": d["symbol"].strip(),
            "exchange": d["exchange"].strip(),
            "sector": d["sector"].strip(),
            "last_price": d["last_price"].replace(",", "")
        })

for letter in LETTERS:
    url = BASE_URL.format(letter=letter)
    print("Fetching:", url)

    r = requests.get(url, headers=HEADERS, timeout=30)
    r.raise_for_status()

    extract_rows(r.text)
    time.sleep(1)

df = pd.DataFrame(rows)

if df.empty:
    raise SystemExit("No rows scraped. Page structure may have changed.")

df = df[df["exchange"] == "NSE"].copy()

df.drop_duplicates(subset=["symbol", "isin"], inplace=True)

df.to_csv("morningstar_sector_master.csv", index=False)

print("Saved:", "morningstar_sector_master.csv")
print("Rows:", len(df))
print(df.head(20))
