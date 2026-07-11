import time
import requests


BASE_URL = "https://www.nseindia.com"


class NSESession:
    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/149.0.0.0 Safari/537.36"
            ),
            "Accept": "*/*",
            "Accept-Language": "en-GB,en;q=0.9",
            "Cache-Control": "no-cache",
            "Pragma": "no-cache",
            "Referer": BASE_URL + "/",
        })
        self.connect()

    def connect(self):
        print("Connecting to NSE...")
        r = self.session.get(BASE_URL, timeout=30)
        print("Homepage HTTP:", r.status_code)

        if r.status_code != 200:
            raise RuntimeError(f"NSE homepage failed: {r.status_code}")

        time.sleep(1)

    def get(self, path, params=None, retries=3):
        url = path if path.startswith("http") else BASE_URL + path

        for attempt in range(1, retries + 1):

            print("\n----------------------------------------")
            print(f"Attempt {attempt}/{retries}")
            print("URL:", url)
            print("PARAMS:", params)

            r = self.session.get(url, params=params, timeout=30)

            print("STATUS:", r.status_code)

            if r.status_code == 200:
                return r

            print("\n----- RESPONSE BODY (first 1000 chars) -----")
            print(r.text[:1000])
            print("--------------------------------------------")

            self.connect()
            time.sleep(2 * attempt)

        raise RuntimeError(f"Failed after {retries} attempts: {url}")
