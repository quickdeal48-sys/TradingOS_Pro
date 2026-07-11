# research/nse_api/test_snapshot_modes.py

from historical import NSEHistorical
import json

hist = NSEHistorical()

modes = [
    "options",
    "contracts",
    "oi",
    "calls-index-vol",
    "puts-index-vol",
    "calls-stock-vol",
    "puts-stock-vol",
]

for mode in modes:
    print("\n" + "=" * 60)
    print("MODE:", mode)

    try:
        data = hist.api.json(
            "/api/snapshot-derivatives-equity",
            params={"index": mode, "limit": 20},
        )

        print(type(data))
        print(data.keys() if isinstance(data, dict) else data)

        with open(f"snapshot_{mode}.json", "w") as f:
            json.dump(data, f, indent=2)

        print("Saved:", f"snapshot_{mode}.json")

    except Exception as e:
        print("FAILED:", e)

