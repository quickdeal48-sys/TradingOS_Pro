from __future__ import annotations

from typing import Any

from .client import HTTPClient


class AnalysisAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def most_active_underlying(self) -> Any:
        return self.http.json("/api/live-analysis-most-active-underlying")

    def oi_spurts_contracts(self) -> Any:
        return self.http.json("/api/live-analysis-oi-spurts-contracts")

    def oi_spurts_underlyings(self) -> Any:
        return self.http.json("/api/live-analysis-oi-spurts-underlyings")
