#!/usr/bin/env python3

from pathlib import Path
import pandas as pd

ROOT = Path(
    "/mnt/e/ATUL+srn+book/"
    "nse-sec-bhavdata-full-master/"
    "nse-sec-bhavdata-full-master"
)

YEAR = "2025"


def main():

    year_folder = ROOT / YEAR

    if not year_folder.exists():
        print(f"Folder not found: {year_folder}")
        return

    csv_files = sorted(year_folder.glob("*.csv"))

    if not csv_files:
        print("No CSV files found.")
        return

    total_files = 0
    total_rows = 0

    print("=" * 70)
    print(f"Scanning {YEAR}")
    print("=" * 70)

    for csv_file in csv_files:

        try:

            df = pd.read_csv(csv_file)

            # Remove leading/trailing spaces from column names
            df.columns = df.columns.str.strip()

            rows = len(df)

            total_files += 1
            total_rows += rows

            print(f"{csv_file.name:<45} {rows:>6} rows")

        except Exception as e:

            print(f"ERROR : {csv_file.name}")
            print(e)

    print()
    print("=" * 70)
    print("SUMMARY")
    print("=" * 70)
    print(f"Files Read : {total_files}")
    print(f"Total Rows : {total_rows:,}")
    print("=" * 70)


if __name__ == "__main__":
    main()
