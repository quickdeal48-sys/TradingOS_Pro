from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Iterable

from .client import HTTPClient


class ReportsAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def daily_catalog(self, key: str) -> Any:
        return self.http.json("/api/daily-reports", {"key": key})

    def monthly_catalog(self, key: str) -> Any:
        return self.http.json("/api/monthly-reports", {"key": key})

    def merged_catalog(self, key: str) -> Any:
        return self.http.json("/api/merged-daily-reports", {"key": key})

    def generate_bundle(self, archives: list[dict[str, Any]], date: str, type_: str = "Archives") -> bytes:
        params = {"archives": json.dumps(archives, separators=(",", ":")), "date": date, "type": type_}
        return self.http.bytes("/api/reports", params)

    def zip_urls(self, urls: Iterable[str], type_: str = "Daily") -> bytes:
        params = {"fileURLs": json.dumps(list(urls), separators=(",", ":")), "type": type_}
        return self.http.bytes("/api/zipem", params)

    def download_url(self, url: str, destination: str | Path) -> Path:
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(self.http.bytes(url))
        return target
