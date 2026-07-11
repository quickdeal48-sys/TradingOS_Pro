import json
import psycopg2


DB = {
    "host": "127.0.0.1",
    "port": 5433,
    "dbname": "trading",
    "user": "postgres",
    "password": "StrongPass123",
}


def get_connection():
    return psycopg2.connect(**DB)


def register_endpoint(
    endpoint,
    page_name,
    category,
    method,
    returns_json,
    returns_csv,
    sample_url,
    sample_response,
    notes
):

    conn = get_connection()
    cur = conn.cursor()

    cur.execute(
        """
        INSERT INTO research.nse_api_catalog
        (
            endpoint,
            page_name,
            category,
            method,
            returns_json,
            returns_csv,
            sample_url,
            sample_response,
            notes
        )
        VALUES
        (
            %s,%s,%s,%s,%s,%s,%s,%s,%s
        )
        ON CONFLICT(endpoint)
        DO UPDATE
        SET
            last_verified = now(),
            sample_url = EXCLUDED.sample_url,
            sample_response = EXCLUDED.sample_response,
            notes = EXCLUDED.notes;
        """,
        (
            endpoint,
            page_name,
            category,
            method,
            returns_json,
            returns_csv,
            sample_url,
            json.dumps(sample_response),
            notes
        )
    )

    conn.commit()
    cur.close()
    conn.close()
def main():

    endpoints = [

        {
            "endpoint": "/api/historicalOR/generateSecurityWiseHistoricalData",
            "page_name": "Historical Security Data",
            "category": "Equity",
            "method": "GET",
            "returns_json": True,
            "returns_csv": False,
            "sample_url": "https://www.nseindia.com/api/historicalOR/generateSecurityWiseHistoricalData",
            "sample_response": {},
            "notes": "Historical equity OHLC, delivery and corporate actions."
        },

        {
            "endpoint": "/api/merged-daily-reports",
            "page_name": "All Reports",
            "category": "Reports",
            "method": "GET",
            "returns_json": True,
            "returns_csv": False,
            "sample_url": "https://www.nseindia.com/api/merged-daily-reports",
            "sample_response": {},
            "notes": "Discovers downloadable report files."
        },

        {
            "endpoint": "/api/reports",
            "page_name": "Reports",
            "category": "Reports",
            "method": "GET",
            "returns_json": True,
            "returns_csv": False,
            "sample_url": "https://www.nseindia.com/api/reports",
            "sample_response": {},
            "notes": "Returns report metadata."
        },

        {
            "endpoint": "/api/allIndices",
            "page_name": "Live Market Indices",
            "category": "Indices",
            "method": "GET",
            "returns_json": True,
            "returns_csv": True,
            "sample_url": "https://www.nseindia.com/api/allIndices?csv=true",
            "sample_response": {},
            "notes": "Live indices. Supports csv=true."
        },

        {
            "endpoint": "/api/marketStatus",
            "page_name": "Market Status",
            "category": "Market",
            "method": "GET",
            "returns_json": True,
            "returns_csv": False,
            "sample_url": "https://www.nseindia.com/api/marketStatus",
            "sample_response": {},
            "notes": "Exchange market status."
        },

        {
            "endpoint": "/api/regularMarketStatus",
            "page_name": "Regular Market Status",
            "category": "Market",
            "method": "GET",
            "returns_json": True,
            "returns_csv": False,
            "sample_url": "https://www.nseindia.com/api/regularMarketStatus",
            "sample_response": {},
            "notes": "Regular trading session status."
        }

    ]

    for ep in endpoints:

        register_endpoint(**ep)

        print("Registered:", ep["endpoint"])

    print("\nCatalog seeded successfully.")


if __name__ == "__main__":

    main()

