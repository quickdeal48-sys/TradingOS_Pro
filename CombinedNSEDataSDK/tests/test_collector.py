import json
from pathlib import Path
from typing import Any

from nsedatasdk.collector import (
    CollectionResult,
    CollectionSummary,
    IntelligenceDrivenCollector,
)


class FakeHTTPClient:
    """Dummy HTTP client for collector tests."""

    def json(
        self,
        endpoint,
        params=None,
        use_cache=None,
    ):
        return {
            "endpoint": endpoint,
            "params": params or {},
            "status": "ok",
        }


def test_collector_loads_endpoint_intelligence(
    tmp_path: Path,
) -> None:

    intelligence_path = tmp_path / "endpoint_intelligence.json"

    intelligence_data: dict[str, Any] = {
        "version": "test",
        "endpoints": [
            {
                "path": "/api/marketStatus",
                "category": "market",
                "parameters": [],
            }
        ],
    }

    intelligence_path.write_text(
        json.dumps(intelligence_data),
        encoding="utf-8",
    )

    collector = IntelligenceDrivenCollector(
        http=FakeHTTPClient(),  # type: ignore[arg-type]
        intelligence_path=intelligence_path,
    )

    assert len(collector.endpoints) == 1
    assert collector.endpoints[0]["path"] == "/api/marketStatus"


def test_find_endpoint(
    tmp_path: Path,
) -> None:

    intelligence_path = tmp_path / "endpoint_intelligence.json"

    intelligence_data = {
        "version": "test",
        "endpoints": [
            {
                "path": "/api/marketStatus",
                "category": "market",
                "parameters": [],
            }
        ],
    }

    intelligence_path.write_text(
        json.dumps(intelligence_data),
        encoding="utf-8",
    )

    collector = IntelligenceDrivenCollector(
        http=FakeHTTPClient(),  # type: ignore[arg-type]
        intelligence_path=intelligence_path,
    )

    assert collector.find_endpoint("/api/marketStatus") is not None
    assert collector.find_endpoint("/api/not-real") is None


def test_collect_endpoint(
    tmp_path: Path,
) -> None:

    intelligence_path = tmp_path / "endpoint_intelligence.json"

    intelligence_data = {
        "version": "test",
        "endpoints": [
            {
                "path": "/api/marketStatus",
                "category": "market",
                "parameters": [],
            }
        ],
    }

    intelligence_path.write_text(
        json.dumps(intelligence_data),
        encoding="utf-8",
    )

    collector = IntelligenceDrivenCollector(
        http=FakeHTTPClient(),  # type: ignore[arg-type]
        intelligence_path=intelligence_path,
    )

    ok = collector.collect_endpoint("/api/marketStatus")

    assert ok.success is True
    assert ok.endpoint == "/api/marketStatus"

    bad = collector.collect_endpoint("/api/not-real")

    assert bad.success is False
    assert bad.error == "Endpoint not found in endpoint intelligence"

def test_collection_summary() -> None:
    results = [
        CollectionResult(
            endpoint="/api/one",
            success=True,
        ),
        CollectionResult(
            endpoint="/api/two",
            success=False,
            error="failed",
        ),
    ]

    summary = CollectionSummary(
        total=2,
        successful=1,
        failed=1,
        duration_seconds=0.25,
        results=results,
    )

    assert summary.total == 2
    assert summary.successful == 1
    assert summary.failed == 1
    assert len(summary.results) == 2

def test_collect_once() -> None:

    collector = IntelligenceDrivenCollector(
        http=FakeHTTPClient(),  # type: ignore[arg-type]
    )

    collector.intelligence["endpoints"] = [
        {"path": "/api/marketStatus"},
        {"path": "/api/not-real"},
    ]

    summary = collector.collect_once()

    assert summary.total == 2
    assert len(summary.results) == 2



