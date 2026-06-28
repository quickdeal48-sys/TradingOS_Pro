import requests
import json

session = requests.Session()

headers = {
    "User-Agent": "Mozilla/5.0",
    "Referer": "https://www.nseindia.com/all-reports"
}

# Get NSE cookies
session.get("https://www.nseindia.com", headers=headers)

url = "https://www.nseindia.com/api/reports"

params = {
    "archives": '[{"name":"Full Bhavcopy and Security Deliverable data","type":"daily-reports","category":"capital-market","section":"equities"}]',
    "date": "30-Sep-2019",
    "type": "equities",
    "mode": "single"
}

r = session.get(
    url,
    params=params,
    headers=headers,
    timeout=30
)

print("HTTP:", r.status_code)

try:
    data = r.json()
    print(json.dumps(data, indent=2)[:5000])
except Exception:
    print(r.text[:5000])
