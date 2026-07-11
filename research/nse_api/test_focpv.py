from historical import NSEHistorical
import json
from collections import Counter

hist = NSEHistorical()

data = hist.fo_cpv(
    **{
        "from": "01-01-2026",
        "to": "08-07-2026",
        "instrumentType": "OPTSTK",
        "symbol": "ABB",
        "year": "2026",
        "expiryDate": "25-AUG-2026",
        "optionType": "CE",
    }
)

print(type(data))

if isinstance(data, dict):
    print(data.keys())

    rows = data["data"]

    print("Rows:", len(rows))

    if rows:
        print(rows[0])

    print("\nUnique strikes:")
    print(len({r["FH_STRIKE_PRICE"] for r in rows}))

    print("\nUnique expiries:")
    print({r["FH_EXPIRY_DT"] for r in rows})

    print("\nUnique option types:")
    print({r["FH_OPTION_TYPE"] for r in rows})

    print("\nUnique symbols:")
    print({r["FH_SYMBOL"] for r in rows})

    counts = Counter(r["FH_TIMESTAMP"] for r in rows)

    print("\nRows per day:")
    for d, c in sorted(counts.items()):
        print(d, c)

    print("\nStrikes by day:\n")
    for day in sorted(counts):
        strikes = sorted(
            {
                r["FH_STRIKE_PRICE"]
                for r in rows
                if r["FH_TIMESTAMP"] == day
            }
        )

        print(day)
        print(strikes)
        print()

    dates = sorted({row["FH_TIMESTAMP"] for row in rows})

    print("\nUnique Dates:")
    print(dates)

    print("\nNumber of unique dates:")
    print(len(dates))

else:
    print(data)

with open("foCPV_sample.json", "w") as f:
    json.dump(data, f, indent=2)

print("Saved foCPV_sample.json")

