from __future__ import annotations

import json
from collections import defaultdict
from pathlib import Path
from typing import Any

BUSINESS_ASSETS = {
    "Market Status": [
        "/api/marketStatus",
        "/api/allMarketStatus",
    ],

    "Option Chain": [
        "/api/option-chain-v3",
        "/api/option-chain-contract-info",
        "/api/option-chain-currency",
    ],

    "OI Spurts": [
        "/api/live-analysis-oi-spurts-contracts",
        "/api/live-analysis-oi-spurts-underlyings",
    ],

    "Most Active": [
        "/api/live-analysis-most-active-underlying",
    ],

    "Derivatives Snapshot": [
        "/api/snapshot-derivatives-equity",
    ],

    "Equity Derivatives": [
        "/api/liveEquity-derivatives",
    ],

    "Currency Derivatives": [
        "/api/currency-derivatives",
        "/api/liveCurrency-derivatives",
    ],

    "Commodity Derivatives": [
        "/api/commodity-futures",
    ],

    "Interest Rate Futures": [
        "/api/irf-derivatives",
        "/api/liveInterest-rate-future",
    ],

    "Historical Spot": [
        "/api/historical-spot-price",
        "/api/historical-spot-price-master",
    ],

    "Reports": [
        "/api/reports",
        "/api/daily-reports",
        "/api/monthly-reports",
        "/api/merged-daily-reports",
        "/api/zipem",
    ],
}



PROJECT_ROOT = Path(__file__).resolve().parents[1]

SOURCE_FILE = (
    PROJECT_ROOT
    / "CombinedNSEDataSDK"
    / "docs"
    / "endpoint_intelligence"
    / "endpoint_intelligence.json"
)

OUTPUT_FILE = (
    PROJECT_ROOT
    / "docs"
    / "01_INFORMATION_ASSETS"
    / "00_NSE_INFORMATION_ASSETS.md"
)


def load_endpoint_intelligence() -> dict[str, Any]:
    if not SOURCE_FILE.exists():
        raise FileNotFoundError(
            f"Endpoint intelligence file not found: {SOURCE_FILE}"
        )

    with SOURCE_FILE.open("r", encoding="utf-8") as handle:
        data = json.load(handle)

    if not isinstance(data, dict):
        raise ValueError("Endpoint intelligence root must be a JSON object")

    endpoints = data.get("endpoints")

    if not isinstance(endpoints, list):
        raise ValueError(
            "Endpoint intelligence must contain an 'endpoints' list"
        )

    return data


def group_endpoints_by_category(
    endpoints: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)

    for endpoint in endpoints:
        category = str(
            endpoint.get("category") or "uncategorized"
        ).strip()

        grouped[category].append(endpoint)

    return dict(grouped)


def group_endpoints_by_business_asset(
    endpoints: list[dict[str, Any]],
) -> dict[str, list[dict[str, Any]]]:

    endpoint_lookup = {
        endpoint.get("path"): endpoint
        for endpoint in endpoints
    }

    grouped: dict[str, list[dict[str, Any]]] = {}

    for asset_name, paths in BUSINESS_ASSETS.items():

        grouped[asset_name] = []

        for path in paths:

            endpoint = endpoint_lookup.get(path)

            if endpoint is not None:
                grouped[asset_name].append(endpoint)

    return grouped


def build_markdown(data: dict[str, Any]) -> str:
    endpoints = data["endpoints"]
    grouped = group_endpoints_by_business_asset(endpoints)

    lines: list[str] = [
        "# NSE Information Assets",
        "",
        "> Generated automatically from endpoint intelligence.",
        "> Do not edit generated endpoint tables manually.",
        "",
        f"- Registry version: `{data.get('version', 'unknown')}`",
        f"- Total endpoints: **{len(endpoints)}**",
        f"- Categories: **{len(grouped)}**",
        f"- Source: `{SOURCE_FILE.relative_to(PROJECT_ROOT)}`",
        "",
        "## Information Asset Summary",
        "",
        "| Information Asset | Endpoint Count |",
        "|---|---:|",

    ]

    for category in sorted(grouped):
        lines.append(
            f"| {category} | {len(grouped[category])} endpoint(s) |"
        )

    for asset_number, category in enumerate(
        sorted(grouped),
        start=1,
    ):

        category_endpoints = sorted(
            grouped[category],
            key=lambda item: str(item.get("path", "")),
        )

        lines.extend(
            [
                "",
                f"## IA-{asset_number:03d} : {category}",
                "",
                "| Endpoint | Cadence | TTL | Stability | Model |",
                "|---|---|---:|---|---|",
            ]
        )

        for endpoint in category_endpoints:
            path = endpoint.get("path", "")
            cadence = endpoint.get("cadence", "")
            ttl = endpoint.get("cache_ttl_seconds", "")
            stability = endpoint.get("stability_label", "")
            model = endpoint.get("response_model_hint", "")

            lines.append(
                f"| `{path}` | {cadence} | {ttl} | "
                f"{stability} | `{model}` |"
            )

    lines.extend(
        [
            "",
            "## Next Stage",
            "",
            "Convert endpoint groups into business-level Information Assets.",
            "",
        ]
    )

    return "\n".join(lines)


def main() -> None:
    data = load_endpoint_intelligence()
    markdown = build_markdown(data)

    OUTPUT_FILE.parent.mkdir(
        parents=True,
        exist_ok=True,
    )

    OUTPUT_FILE.write_text(
        markdown,
        encoding="utf-8",
    )

    print(f"Generated: {OUTPUT_FILE}")
    print(f"Endpoints: {len(data['endpoints'])}")


if __name__ == "__main__":
    main()

