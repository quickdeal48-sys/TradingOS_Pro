from session import NSESession


def main():
    client = NSESession()

    r = client.get("/api/marketStatus")

    print("API HTTP:", r.status_code)
    print("Content-Type:", r.headers.get("content-type"))
    print(r.text[:500])


if __name__ == "__main__":
    main()

