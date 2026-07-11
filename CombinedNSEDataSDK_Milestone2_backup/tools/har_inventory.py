#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from urllib.parse import parse_qs, urlparse


def main() -> None:
    parser = argparse.ArgumentParser(description="Inventory NSE API endpoints in a HAR file")
    parser.add_argument("har", type=Path)
    args = parser.parse_args()
    data = json.loads(args.har.read_text(encoding="utf-8"))
    found = defaultdict(lambda: {"count": 0, "statuses": Counter(), "params": Counter()})
    for entry in data["log"]["entries"]:
        parsed = urlparse(entry["request"]["url"])
        if parsed.netloc.endswith("nseindia.com") and parsed.path.startswith("/api/"):
            row = found[parsed.path]
            row["count"] += 1
            row["statuses"][entry["response"]["status"]] += 1
            for key in parse_qs(parsed.query):
                row["params"][key] += 1
    for endpoint, row in sorted(found.items()):
        print(endpoint, "calls=", row["count"], "params=", dict(row["params"]), "statuses=", dict(row["statuses"]))


if __name__ == "__main__":
    main()
