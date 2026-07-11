#!/usr/bin/env python3
"""Command-line endpoint discovery utility."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

# Allow direct execution from an unpacked SDK before editable installation.
SDK_ROOT = Path(__file__).resolve().parents[1]
if str(SDK_ROOT) not in sys.path:
    sys.path.insert(0, str(SDK_ROOT))

from nsedatasdk.discovery import EndpointDiscoveryEngine, load_registry


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Scan NSE HAR/ZIP captures and build a deduplicated endpoint registry."
    )
    parser.add_argument("inputs", nargs="+", help="HAR files, ZIP files, or directories")
    parser.add_argument("-o", "--output", default="endpoint_discovery", help="Output directory")
    parser.add_argument("--include-archives", action="store_true", help="Include nsearchives file URLs")
    parser.add_argument("--diff", metavar="OLD_REGISTRY", help="Compare with an older endpoint_registry.json")
    return parser


def main() -> int:
    args = build_parser().parse_args()
    engine = EndpointDiscoveryEngine(include_archive_urls=args.include_archives)
    summary = engine.scan(args.inputs)
    paths = engine.write_outputs(summary, args.output)

    print("=" * 64)
    print("NSE ENDPOINT DISCOVERY COMPLETE")
    print("=" * 64)
    print(f"HAR files scanned : {summary.har_files_scanned}")
    print(f"Total requests    : {summary.total_requests}")
    print(f"NSE API requests  : {summary.api_requests}")
    print(f"Unique endpoints  : {len(summary.endpoints)}")
    for name, path in paths.items():
        print(f"{name:18}: {path}")

    if args.diff:
        diff = engine.diff(load_registry(args.diff), summary)
        diff_path = Path(args.output) / "endpoint_diff.json"
        diff_path.write_text(json.dumps(diff, indent=2), encoding="utf-8")
        print(f"diff              : {diff_path}")
        print(f"Added endpoints   : {len(diff['added'])}")
        print(f"Removed endpoints : {len(diff['removed'])}")
        print(f"Changed endpoints : {len(diff['changed'])}")

    if summary.failures:
        print(f"Warnings          : {len(summary.failures)} (see JSON/Markdown report)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
