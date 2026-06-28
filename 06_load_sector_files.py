import pandas as pd
import psycopg2
from pathlib import Path

DB_CONFIG = {
    "dbname": "trading",
    "user": "postgres",
    "host": "/var/run/postgresql",
    "port": 5433
}

SECTOR_FILES = {
    "/mnt/e/Chemical Sector.csv": "Chemicals",
    "/mnt/e/FMCG Stocks.csv": "FMCG",
    "/mnt/e/Finance Stocks.csv": "Financial_Services",
    "/mnt/e/Cement Stocks.csv": "Cement",
    "/mnt/e/Private Bank Stocks.csv": "Private_Bank",
    "/mnt/e/Auto Stocks.csv": "Auto",
    "/mnt/e/IT Stocks.csv": "Information_Technology",
    "/mnt/e/Petroleum Sector.csv": "Petroleum",
    "/mnt/e/Pharmaceutical Sector.csv": "Pharma"
}

conn = psycopg2.connect(**DB_CONFIG)
cur = conn.cursor()

cur.execute("""
CREATE TABLE IF NOT EXISTS research.sector_import_v2
(
    sector text,
    company_name text,
    source_file text
);
""")

cur.execute("TRUNCATE TABLE research.sector_import_v2;")

total_rows = 0

for file_path, sector in SECTOR_FILES.items():
    path = Path(file_path)

    if not path.exists():
        print(f"Missing: {file_path}")
        continue

    print(f"Loading: {file_path}")

    df = pd.read_csv(path)

    if "Name" not in df.columns:
        print(f"No Name column: {file_path}")
        continue

    rows = []

    for name in df["Name"].dropna():
        rows.append((sector, str(name).strip(), path.name))

    cur.executemany(
        """
        INSERT INTO research.sector_import_v2
        (sector, company_name, source_file)
        VALUES (%s, %s, %s)
        """,
        rows
    )

    conn.commit()
    total_rows += len(rows)

    print(f"{sector}: {len(rows)} rows loaded")

print(f"\nTOTAL ROWS LOADED: {total_rows}")

cur.close()
conn.close()
