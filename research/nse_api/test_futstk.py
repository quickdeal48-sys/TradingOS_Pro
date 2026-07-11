from historical import NSEHistorical
import json
from collections import Counter

hist = NSEHistorical()

data = hist.fo_cpv(
    **{
        "from": "01-07-2026",
        "to": "08-07-2026",
        "instrumentType": "FUTSTK",
        "symbol": "ABB"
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
    print("\nUnique expiries:")
    print(sorted({r["FH_EXPIRY_DT"] for r in rows}))

    print("\nUnique symbols:")
    print(sorted({r["FH_SYMBOL"] for r in rows}))

    print("\nInstrument types:")
    print(sorted({r["FH_INSTRUMENT"] for r in rows}))

    # -------------------------------
    # Rows per expiry
    # -------------------------------
    print("\nRows per expiry:")

    expiry_counts = Counter(r["FH_EXPIRY_DT"] for r in rows)

    for expiry, count in sorted(expiry_counts.items()):
        print(expiry, count)

    # -------------------------------
    # Rows per day
    # -------------------------------
    print("\nRows per day:")

    day_counts = Counter(r["FH_TIMESTAMP"] for r in rows)

    for day, count in sorted(day_counts.items()):
        print(day, count)

    # -------------------------------
    # Expiries available each day
    # -------------------------------
    print("\nExpiries by day:\n")

    for day in sorted(day_counts):
        expiries = sorted({
            r["FH_EXPIRY_DT"]
            for r in rows
            if r["FH_TIMESTAMP"] == day
        })

        print(day)
        print(expiries)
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
with open("FUTSTK_ABB_sample.json", "w") as f:
    json.dump(data, f, indent=2)

print("\nSaved FUTSTK_ABB_sample.json")

