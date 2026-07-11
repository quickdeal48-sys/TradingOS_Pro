#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import sys
import zipfile
from pathlib import Path
from urllib.parse import urlparse

from nsedatasdk.modelgen import decode_har_response, snake_case


def iter_hars(path: Path):
    if path.is_dir():
        for child in path.rglob("*.har"):
            yield child.name, child.read_text(encoding="utf-8", errors="replace")
    elif path.suffix.lower() == ".zip":
        with zipfile.ZipFile(path) as zf:
            for name in zf.namelist():
                if name.lower().endswith(".har"):
                    yield f"{path.name}!{name}", zf.read(name).decode("utf-8", errors="replace")
    elif path.suffix.lower() == ".har":
        yield path.name, path.read_text(encoding="utf-8", errors="replace")


def main() -> int:
    parser = argparse.ArgumentParser(description="Extract JSON response samples from HAR/ZIP captures")
    parser.add_argument("inputs", nargs="+")
    parser.add_argument("--output", default="response_samples")
    parser.add_argument("--max-per-endpoint", type=int, default=25)
    args = parser.parse_args()

    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    counts: dict[str, int] = {}
    extracted = 0

    for raw_input in args.inputs:
        path = Path(raw_input)
        if not path.exists():
            print(f"warning: not found: {path}", file=sys.stderr)
            continue
        for source, text in iter_hars(path):
            try:
                har = json.loads(text)
            except Exception as exc:
                print(f"warning: invalid HAR {source}: {exc}", file=sys.stderr)
                continue
            for entry in har.get("log", {}).get("entries", []):
                request = entry.get("request", {})
                url = request.get("url", "")
                parsed = urlparse(url)
                if parsed.netloc != "www.nseindia.com" or not parsed.path.startswith("/api/"):
                    continue
                response = entry.get("response", {})
                if int(response.get("status", 0)) != 200:
                    continue
                data = decode_har_response(response.get("content", {}))
                if data is None:
                    continue
                path_key = parsed.path
                index = counts.get(path_key, 0)
                if index >= args.max_per_endpoint:
                    continue
                counts[path_key] = index + 1
                stem = snake_case(path_key.split("/")[-1])
                target = out / stem / f"sample_{index + 1:03d}.json"
                target.parent.mkdir(parents=True, exist_ok=True)
                payload = {
                    "_meta": {
                        "path": path_key,
                        "url": url,
                        "source": source,
                        "status": response.get("status"),
                        "content_type": response.get("content", {}).get("mimeType"),
                    },
                    "data": data,
                }
                target.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
                extracted += 1

    print(f"Endpoints captured : {len(counts)}")
    print(f"Samples extracted  : {extracted}")
    print(f"Output             : {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
