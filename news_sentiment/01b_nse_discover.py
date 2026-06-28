import requests
from bs4 import BeautifulSoup

session = requests.Session()

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "en-US,en;q=0.9",
    "Referer": "https://www.nseindia.com/",
    "Connection": "keep-alive"
}

try:
    print("Step 1: Getting NSE homepage...")
    home = session.get(
        "https://www.nseindia.com",
        headers=headers,
        timeout=30
    )

    print("Homepage Status:", home.status_code)

    print("\nStep 2: Getting Corporate Announcements page...")

    url = (
        "https://www.nseindia.com/companies-listing/"
        "corporate-filings-announcements"
    )

    r = session.get(
        url,
        headers=headers,
        timeout=30
    )

    print("Page Status:", r.status_code)
    print("Page Length:", len(r.text))

    print("\n===== FIRST 3000 CHARACTERS =====\n")
    print(r.text[:3000])

    print("\n===== SEARCHING FOR API REFERENCES =====\n")

    soup = BeautifulSoup(r.text, "html.parser")

    scripts = soup.find_all("script")

    found = False

    for script in scripts:
        content = str(script)

        if "/api/" in content:
            found = True
            print("\nPossible API Reference Found:\n")
            print(content[:1000])

    if not found:
        print("No API reference found in script tags.")

except Exception as e:
    print("ERROR:", str(e))
