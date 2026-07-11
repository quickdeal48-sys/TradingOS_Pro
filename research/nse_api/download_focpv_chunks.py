from datetime import datetime, timedelta
import json

from historical import NSEHistorical

hist = NSEHistorical()

# ------------------------------------
# USER SETTINGS
# ------------------------------------

SYMBOL = "ABB"
INSTRUMENT = "OPTSTK"
OPTION_TYPE = "CE"
EXPIRY = "25-AUG-2026"
YEAR = "2026"

START = datetime.strptime("01-06-2026", "%d-%m-%Y")
END   = datetime.strptime("08-07-2026", "%d-%m-%Y")

WINDOW_DAYS = 2

# ------------------------------------

current_to = END

all_rows = []

while current_to >= START:

    current_from = current_to - timedelta(days=WINDOW_DAYS-1)

    if current_from < START:
        current_from = START

    print()
    print("=" * 60)
    print(
        current_from.strftime("%d-%m-%Y"),
        "->",
        current_to.strftime("%d-%m-%Y")
    )

    try:

        data = hist.fo_cpv(
            **{
                "from": current_from.strftime("%d-%m-%Y"),
                "to": current_to.strftime("%d-%m-%Y"),
                "instrumentType": INSTRUMENT,
                "symbol": SYMBOL,
                "year": YEAR,
                "expiryDate": EXPIRY,
                "optionType": OPTION_TYPE,
            }
        )

        rows = data["data"]

        print("Rows:", len(rows))

        all_rows.extend(rows)

    except Exception as e:

        print("FAILED:", e)

    current_to = current_from - timedelta(days=1)

print()
print("=" * 60)
print("TOTAL ROWS:", len(all_rows))

# ------------------------------------
# Check for duplicate records
# ------------------------------------

keys = [
    (
        r["FH_TIMESTAMP"],
        r["FH_STRIKE_PRICE"],
        r["FH_EXPIRY_DT"],
        r["FH_OPTION_TYPE"],
    )
    for r in all_rows
]

unique = set(keys)

print()
print("Unique records :", len(unique))
print("Duplicate rows :", len(all_rows) - len(unique))


with open("ABB_download.json", "w") as f:
    json.dump(all_rows, f, indent=2)

print("Saved ABB_download.json")

