import re
import requests

session = requests.Session()

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9"
}

session.get(
    "https://www.nseindia.com",
    headers=headers,
    timeout=30
)

url = (
    "https://www.nseindia.com/"
    "companies-listing/corporate-filings-announcements"
)

r = session.get(
    url,
    headers=headers,
    timeout=30
)

html = r.text

patterns = [
    r"/api/[A-Za-z0-9_\-/\?\=&]+",
    r'https://www\.nseindia\.com/api/[A-Za-z0-9_\-/\?\=&]+'
]

found = set()

for pattern in patterns:
    matches = re.findall(pattern, html)

    for m in matches:
        found.add(m)

print("\nFOUND API REFERENCES\n")

for x in sorted(found):
    print(x)

print("\nTOTAL FOUND:", len(found))
