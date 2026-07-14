#!/usr/bin/env python3
from __future__ import annotations

import argparse
import gzip
import json
import sys
from pathlib import Path

from nsedatasdk.modelgen import (
    SchemaNode,
    endpoint_model_name,
    generate_pydantic_module,
    infer_many,
    pascal_case,
    save_schema,
    schema_diff,
)


def collect_samples(path: Path) -> dict[str, list[object]]:
    if path.is_file():
        files = [path]
    else:
        files = [
            f
            for f in sorted(path.rglob("*"))
            if (
                f.suffix in (".json", ".gz")
                and not f.name.endswith(".meta.json")
            )
        ]

    grouped: dict[str, list[object]] = {}
    for file in files:
        try:
            if file.suffix == ".gz":
                with gzip.open(file, "rt", encoding="utf-8") as fp:
                    payload = json.load(fp)
            else:
                payload = json.loads(
                    file.read_text(encoding="utf-8")
                )
        except Exception:
            continue

        endpoint = None
        data = payload


        # Skip collector status files.
        if (
            isinstance(payload, dict)
            and payload.get("status") == "ok"
            and "endpoint" in payload
            and "marketState" not in payload
        ):
            continue

        if isinstance(payload, dict) and "_meta" in payload and "data" in payload:
            endpoint = payload.get("_meta", {}).get("path")
            data = payload["data"]

        if endpoint is None:
            if "api_marketStatus" in str(file):
                endpoint = "/api/marketStatus"
            else:
                endpoint = f"/api/{file.stem}"

        grouped.setdefault(endpoint, []).append(data)
    return grouped


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate Pydantic v2 models from captured JSON samples")
    parser.add_argument("samples", help="JSON sample file or directory")
    parser.add_argument("--output", default="nsedatasdk/generated_models")
    parser.add_argument("--schemas", default="schemas")
    parser.add_argument("--diff-against", default=None)
    args = parser.parse_args()

    grouped = collect_samples(Path(args.samples))
    out_dir, schema_dir = Path(args.output), Path(args.schemas)
    out_dir.mkdir(parents=True, exist_ok=True)
    schema_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "__init__.py").write_text('"""Auto-generated Pydantic response models."""\n', encoding="utf-8")

    report = {"endpoints": len(grouped), "models": [], "diffs": {}}
    for endpoint, samples in sorted(grouped.items()):
        schema = infer_many(samples)
        model_name = endpoint_model_name(endpoint)
        module_name = endpoint.strip("/").split("/")[-1].replace("-", "_").lower() or "response"
        code = generate_pydantic_module(schema, model_name, f"Generated from {endpoint} samples.")
        (out_dir / f"{module_name}.py").write_text(code, encoding="utf-8")
        schema_path = schema_dir / f"{module_name}.schema.json"

        if args.diff_against:
            old_path = Path(args.diff_against) / schema_path.name
            if old_path.exists():
                old_payload = json.loads(old_path.read_text(encoding="utf-8"))
                old_schema = SchemaNode.from_dict(old_payload["schema"])
                changes = schema_diff(old_schema, schema)
                if changes:
                    report["diffs"][endpoint] = changes

        save_schema(schema, schema_path, metadata={"path": endpoint, "samples": len(samples), "model": model_name})
        report["models"].append({"endpoint": endpoint, "model": model_name, "module": module_name, "samples": len(samples)})
        print(f"generated {model_name:<45} samples={len(samples)}")

    Path("model_generation_report.json").write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(f"\nGenerated {len(report['models'])} model modules")
    print("Report: model_generation_report.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
