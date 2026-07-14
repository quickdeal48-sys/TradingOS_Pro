from __future__ import annotations

import gzip
import json
from pathlib import Path

from nsedatasdk.loaders.market_status import MarketStatusLoader

payload_file = Path(
    "../data/nse/raw/api_marketStatus/2026/07/12/"
    "20260712T045840_961198Z.json.gz"
)

with gzip.open(payload_file, "rt", encoding="utf-8") as f:
    payload = json.load(f)

metadata = {
    "endpoint": "/api/marketStatus",
    "collected_at_utc": "2026-07-12T04:58:40Z",
}

loader = MarketStatusLoader()

rows = loader.parse(payload, metadata)

print(f"Rows returned: {len(rows)}")
print()

print(rows[0])
print()

for key, value in rows[0].items():
    print(f"{key:25} {type(value).__name__:15} {value}")

