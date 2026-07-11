from historical import NSEHistorical

hist = NSEHistorical()

data = hist.fo_cpv(
    **{
        "from": "01-07-2026",
        "to": "08-07-2026",
        "instrumentType": "FUTIDX",
        "symbol": "NIFTY"
    }
)

print(type(data))
print(data.keys())

rows = data["data"]

print("Rows:", len(rows))

if rows:
    print(rows[0])

