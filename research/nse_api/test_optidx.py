from historical import NSEHistorical
import json
from collections import Counter

hist = NSEHistorical()

data = hist.fo_cpv(
    **{
        "from": "07-07-2026",
        "to": "08-07-2026",
        "instrumentType": "OPTIDX",
        "symbol": "NIFTY",
        "year": "2026",
        "expiryDate": "14-JUL-2026",
        "optionType": "CE"
    }
)

print(type(data))

if isinstance(data, dict):
    print(data.keys())

    rows = data["data"]

    print("Rows:", len(rows))

    if rows:
        print(rows[0])

    # -------------------------------
    # What contracts are returned?
    # -------------------------------
    print("\nUnique strikes:")
    print(len({r["FH_STRIKE_PRICE"] for r in rows}))

    print("\nUnique expiries:")
    print(sorted({r["FH_EXPIRY_DT"] for r in rows}))

    print("\nUnique option types:")
    print(sorted({r["FH_OPTION_TYPE"] for r in rows}))

    print("\nUnique symbols:")
    print(sorted({r["FH_SYMBOL"] for r in rows}))

    # -------------------------------
    # Rows per day
    # -------------------------------
    counts = Counter(r["FH_TIMESTAMP"] for r in rows)

    print("\nRows per day:")

    for day, count in sorted(counts.items()):
        print(day, count)

    # -------------------------------
    # Strikes by day
    # -------------------------------
    print("\nStrikes by day:\n")

    for day in sorted(counts):
        strikes = sorted({
            r["FH_STRIKE_PRICE"]
            for r in rows
            if r["FH_TIMESTAMP"] == day
        })

        print(day)
        print(strikes)
        print()

    # -------------------------------
    # Unique dates
    # -------------------------------
    dates = sorted({r["FH_TIMESTAMP"] for r in rows})

    print("\nUnique Dates:")
    print(dates)

    print("\nNumber of unique dates:")
    print(len(dates))

else:
    print(data)

# -------------------------------
# Save the complete JSON response
# -------------------------------
with open("OPTIDX_NIFTY_sample.json", "w") as f:
    json.dump(data, f, indent=2)

print("\nSaved OPTIDX_NIFTY_sample.json")

