import time
import requests


HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 "
        "Chrome/149.0.0.0 Safari/537.36"
    ),
    "Accept": "*/*",
    "Accept-Language": "en-GB,en;q=0.9",
    "Referer": "https://www.nseindia.com/report-detail/eq_security",
}


class NSEClient:

    def __init__(self):

        self.session = None

        self.requests_since_refresh = 0

        self.connect()
    def connect(self):

        print("Connecting to NSE...")

        self.session = requests.Session()

        self.session.headers.update(HEADERS)

        self.session.get(
            "https://www.nseindia.com/",
            timeout=30
        )

        time.sleep(1)

        self.session.get(
            "https://www.nseindia.com/report-detail/eq_security",
            timeout=30
        )

        time.sleep(1)

        self.requests_since_refresh = 0

        return self.session
    def refresh(self):

        print("\nRefreshing NSE session...\n")

        return self.connect()
    def get(
        self,
        url,
        **kwargs
    ):

        if not url.startswith("http"):

            url = "https://www.nseindia.com" + url

        for attempt in range(3):

            try:

                response = self.session.get(
                    url,
                    timeout=30,
                    **kwargs
                )

                self.requests_since_refresh += 1

                if self.requests_since_refresh >= 40:

                    self.refresh()

                response.raise_for_status()

                return response

            except Exception as e:

                print(
                    f"Attempt {attempt+1}/3 failed:",
                    e
                )

                if attempt == 2:

                    raise

                self.refresh()

                time.sleep(
                    5 * (attempt + 1)
                )
if __name__ == "__main__":

    client = NSEClient()

    r = client.get("/api/marketStatus")

    print(r.status_code)

    print(r.text[:500])

