import requests

session = requests.Session()

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0 Safari/537.36"
    ),
    "Accept-Language": "en-US,en;q=0.9",
    "Accept": "application/json,text/plain,*/*",
    "Referer": "https://www.nseindia.com/"
}

# Establish cookies
home = session.get(
    "https://www.nseindia.com",
    headers=headers,
    timeout=30
)

print("Home:", home.status_code)

url = (
    "https://www.nseindia.com/api/"
    "corporate-announcements-subject"
    "?index=equities"
)

r = session.get(
    url,
    headers=headers,
    timeout=30
)

print("API:", r.status_code)
print("Content-Type:", r.headers.get("content-type"))

try:
    data = r.json()

    print("Records:", len(data))

    if len(data) > 0:
        print("\nFirst Record:\n")
        for k, v in data[0].items():
            print(f"{k}: {v}")

except Exception:
    print(r.text[:1000])
