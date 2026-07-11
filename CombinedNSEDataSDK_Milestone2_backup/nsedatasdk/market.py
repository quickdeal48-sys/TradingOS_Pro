from __future__ import annotations

from typing import Any

from .client import HTTPClient


class MarketAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def status(self) -> dict[str, Any]:
        return self.http.json("/api/marketStatus")

    def all_status(self) -> Any:
        return self.http.json("/api/allMarketStatus")

    def master_quote(self) -> Any:
        return self.http.json("/api/master-quote")

    def preopen_fno(self, key: str = "FUTSTK", csv: bool = False, value_format: str = "crores") -> Any:
        params = {"key": key}
        if csv:
            params.update({"csv": "true", "selectValFormat": value_format})
            return self.http.text("/api/market-data-pre-open-fno", params)
        return self.http.json("/api/market-data-pre-open-fno", params)

    def preopen_chart(self) -> Any:
        return self.http.json("/api/chart-databyindex-preopen")
