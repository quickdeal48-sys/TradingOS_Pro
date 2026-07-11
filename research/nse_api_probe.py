import json
from pathlib import Path

import psycopg2

from nse_session import NSESession


DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


OUTPUT = Path("/mnt/e/Trading_Data/NSE_API")


OUTPUT.mkdir(parents=True, exist_ok=True)


def get_connection():
    return psycopg2.connect(**DB)
def update_catalog(
    endpoint,
    sample_response,
    headers=None,
    query_parameters=None
):

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        UPDATE research.nse_api_catalog
        SET
            sample_response = %s,
            headers = %s,
            query_parameters = %s,
            last_verified = now()
        WHERE endpoint = %s
        """,
        (
            json.dumps(sample_response),
            json.dumps(headers or {}),
            json.dumps(query_parameters or {}),
            endpoint
        )
    )

    conn.commit()

    cur.close()
    conn.close()


def save_json(endpoint, data):

    filename = (
        endpoint.strip("/")
                .replace("/", "_")
                .replace("?", "_")
                .replace("&", "_")
                .replace("=", "_")
        + ".json"
    )

    outfile = OUTPUT / filename

    with open(outfile, "w", encoding="utf-8") as f:
        json.dump(
            data,
            f,
            indent=2,
            ensure_ascii=False
        )

    print("Saved:", outfile)

    return outfile
def probe_endpoint(endpoint, params=None):

    if params is None:
        params = {}

    session = NSESession()

    print("\n====================================")
    print("Probing :", endpoint)
    print("Parameters :", params)
    print("====================================")

    response = session.session.get(
        f"https://www.nseindia.com{endpoint}",
        params=params,
        timeout=30
    )

    print("HTTP :", response.status_code)

    response.raise_for_status()

    data = response.json()

    save_json(endpoint, data)

    update_catalog(
        endpoint=endpoint,
        sample_response=data,
        headers=dict(response.request.headers),
        query_parameters=params
    )

    print()

    print("Top-level keys:")

    if isinstance(data, dict):

        for k in data.keys():
            print("  •", k)

    elif isinstance(data, list):

        print("List length :", len(data))

        if len(data):

            if isinstance(data[0], dict):

                print("Fields:")

                for k in data[0].keys():
                    print("  •", k)

    return data
def main():

    endpoints = [

        "/api/allIndices",
        "/api/marketStatus",
        "/api/regularMarketStatus"

    ]

    for endpoint in endpoints:

        try:

            probe_endpoint(endpoint)

        except Exception as e:

            print("\nFAILED :", endpoint)
            print(e)


if __name__ == "__main__":

    main()

