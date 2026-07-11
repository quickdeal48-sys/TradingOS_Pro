#!/usr/bin/env python3
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from nsedatasdk.intelligence import build_intelligence, write_intelligence


def main() -> int:
    parser = argparse.ArgumentParser(description="Build NSE endpoint intelligence from a discovery registry and optional HAR files.")
    parser.add_argument("registry", help="Path to endpoint_registry.json")
    parser.add_argument("har", nargs="*", help="Optional HAR, ZIP, or directories containing HAR files")
    parser.add_argument("--output", default="endpoint_intelligence", help="Output directory")
    args = parser.parse_args()

    report = build_intelligence(args.registry, args.har)
    paths = write_intelligence(report, args.output)
    print("=" * 64)
    print("NSE ENDPOINT INTELLIGENCE COMPLETE")
    print("=" * 64)
    print(f"Endpoints profiled : {report.summary['endpoint_count']}")
    print(f"HAR sources        : {report.generated_from_hars}")
    print(f"Stable             : {report.summary['stable']}")
    print(f"Generally stable   : {report.summary['generally_stable']}")
    print(f"Experimental       : {report.summary['experimental']}")
    print(f"Fragile            : {report.summary['fragile']}")
    for kind, path in paths.items():
        print(f"{kind:18}: {path}")
    if report.warnings:
        print(f"Warnings           : {len(report.warnings)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
