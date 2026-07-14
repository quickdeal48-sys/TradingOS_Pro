from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from .client import HTTPClient
from .collector_config import CollectorConfig
from .storage import StorageManager
from .parameter_resolver import ParameterResolver



@dataclass(slots=True)
class CollectionResult:
    endpoint: str
    success: bool
    payload_path: Path | None = None
    metadata_path: Path | None = None
    error: str | None = None

@dataclass(slots=True)
class CollectionSummary:
    total: int
    successful: int
    failed: int
    duration_seconds: float
    results: list[CollectionResult]


class IntelligenceDrivenCollector:
    """Collector driven by endpoint_intelligence.json."""

    def __init__(
        self,
        http: HTTPClient,
        collector_config: CollectorConfig | None = None,
        intelligence_path: str | Path | None = None,
        processor: Any | None = None,
    ) -> None:

        self.http = http
        self.config = collector_config or CollectorConfig()
        self.storage = StorageManager(self.config)
        self.parameter_resolver = ParameterResolver({})
        self.processor = processor


        if intelligence_path is None:
            intelligence_path = (
                Path(__file__).resolve().parent.parent
                / "docs"
                / "endpoint_intelligence"
                / "endpoint_intelligence.json"
            )

        self.intelligence_path = Path(intelligence_path)
        self.intelligence = self._load_intelligence()

    def _load_intelligence(self) -> dict[str, Any]:

        if not self.intelligence_path.exists():
            raise FileNotFoundError(
                f"Endpoint intelligence file not found: "
                f"{self.intelligence_path}"
            )

        data = json.loads(
            self.intelligence_path.read_text(
                encoding="utf-8"
            )
        )

        if not isinstance(data, dict):
            raise ValueError(
                "endpoint_intelligence.json must contain a JSON object"
            )

        if "endpoints" not in data:
            raise ValueError(
                "endpoint_intelligence.json has no 'endpoints' key"
            )

        if not isinstance(data["endpoints"], list):
            raise ValueError(
                "'endpoints' must be a list"
            )

        return data

    @property
    def endpoints(self) -> list[dict[str, Any]]:
        return self.intelligence["endpoints"]

    def find_endpoint(
        self,
        endpoint: str,
    ) -> dict[str, Any] | None:

        for item in self.endpoints:
            if item.get("path") == endpoint:
                return item

        return None

    def collect_endpoint(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        use_cache: bool | None = None,
    ) -> CollectionResult:

        endpoint_info = self.find_endpoint(endpoint)

        if endpoint_info is None:
            return CollectionResult(
                endpoint=endpoint,
                success=False,
                error="Endpoint not found in endpoint intelligence",
            )

        request_params = dict(params or {})

        try:
            resolved_params = self.parameter_resolver.resolve(
                endpoint_info,
                request_params,
            )

            payload = self.http.json(
                endpoint,
                resolved_params,
                use_cache=use_cache,
            )

            metadata = {
                "endpoint": endpoint,
                "parameters": request_params,
                "category": endpoint_info.get("category"),
                "stability_label": endpoint_info.get(
                    "stability_label"
                ),
                "stability_score": endpoint_info.get(
                    "stability_score"
                ),
                "cache_ttl_seconds": endpoint_info.get(
                    "cache_ttl_seconds"
                ),
                "cadence": endpoint_info.get("cadence"),
                "response_model_hint": endpoint_info.get(
                    "response_model_hint"
                ),
                "collected_at_utc": datetime.now(
                    UTC
                ).isoformat(),
                "validation_status": "not_run",
            }

            storage_result = self.storage.save_payload(
                endpoint=endpoint,
                payload=payload,
                metadata=metadata,
            )

            return CollectionResult(
                endpoint=endpoint,
                success=True,
                payload_path=storage_result.payload_path,
                metadata_path=storage_result.metadata_path,
            )

        except Exception as exc:
            return CollectionResult(
                endpoint=endpoint,
                success=False,
                error=f"{type(exc).__name__}: {exc}",
            )

    def collect_once(
        self,
        endpoints: list[str] | None = None,
        *,
        use_cache: bool | None = None,
    ) -> CollectionSummary:

        import time

        started = time.perf_counter()

        endpoint_list = (
            endpoints
            if endpoints is not None
            else [
                item["path"]
                for item in self.endpoints
            ]
        )

        results: list[CollectionResult] = []

        successful = 0
        failed = 0

        for endpoint in endpoint_list:

            result = self.collect_endpoint(
                endpoint,
                use_cache=use_cache,
            )

            results.append(result)

            if result.success:
                successful += 1
            else:
                failed += 1

        duration = time.perf_counter() - started

        return CollectionSummary(
            total=len(endpoint_list),
            successful=successful,
            failed=failed,
            duration_seconds=duration,
            results=results,
        )

    def collect_forever(
        self,
        interval_seconds: float = 30.0,
        endpoints: list[str] | None = None,
        *,
        use_cache: bool | None = None,
    ) -> None:

        import time

        print("Starting continuous collection...")
        print("Press Ctrl+C to stop.")
        print()

        try:

            while True:

                started = time.strftime(
                    "%Y-%m-%d %H:%M:%S"
                )

                print(f"[{started}] Starting collection cycle")

                summary = self.collect_once(
                    endpoints=endpoints,
                    use_cache=use_cache,
                )

                print(
                    f"Completed: "
                    f"{summary.successful}/{summary.total} successful, "
                    f"{summary.failed} failed "
                    f"in {summary.duration_seconds:.2f}s"
                )

                print(
                    f"Sleeping {interval_seconds} seconds..."
                )

                print()

                time.sleep(interval_seconds)

        except KeyboardInterrupt:

            print()
            print("Collector stopped by user.")



