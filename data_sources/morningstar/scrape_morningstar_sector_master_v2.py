import string
import time
import requests
import pandas as pd
from bs4 import BeautifulSoup

BASE_URL = "https://www.morningstar.in/equities/{letter}.aspx"

HEADERS = {
    "User-Agent": "Mozilla/5.0"
}

letters = list(string.ascii_uppercase) + ["1"]

rows = []

for letter in letters:

    url = BASE_URL.format(letter=letter)

    print(f"Fetching {url}")

    r = requests.get(url, headers=HEADERS, timeout=30)

    if r.status_code != 200:
        print("Failed:", url)
        continue

    soup = BeautifulSoup(r.text, "html.parser")

    table_rows = soup.select(
        "table.mds-data-table tbody tr.mds-data-table__row"
    )

    print("Rows found:", len(table_rows))

    for tr in table_rows:

        tds = tr.find_all("td")

        if len(tds) < 6:
            continue

        company = tds[0].get_text(" ", strip=True)

        isin = tds[1].get_text(" ", strip=True)
        isin = isin.replace("ISIN :", "").strip()

        symbol = tds[2].get_text(" ", strip=True)
        symbol = symbol.replace("Symbol :", "").strip()

        exchange = tds[3].get_text(" ", strip=True)
        exchange = exchange.replace("Exchange :", "").strip()

        sector = tds[4].get_text(" ", strip=True)
        sector = sector.replace("Sector :", "").strip()

        price = tds[5].get_text(" ", strip=True)
        price = price.replace("Last Price :", "").strip()

        rows.append({
            "company_name": company,
            "isin": isin,
            "symbol": symbol,
            "exchange": exchange,
            "sector": sector,
            "last_price": price
        })

    time.sleep(1)

df = pd.DataFrame(rows)

print()
print("Total rows:", len(df))

df.drop_duplicates(inplace=True)

df.to_csv(
    "morningstar_sector_master.csv",
    index=False
)

print("Saved morningstar_sector_master.csv")

print(df.head())
