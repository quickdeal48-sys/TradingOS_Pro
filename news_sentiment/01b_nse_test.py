import requests

url = "https://www.nseindia.com"

headers = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/137.0.0.0 Safari/537.36"
    )
}

try:
    r = requests.get(url, headers=headers, timeout=20)

    print("Status:", r.status_code)
    print("Length:", len(r.text))

except Exception as e:
    print("ERROR:", e)
