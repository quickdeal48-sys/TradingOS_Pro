from __future__ import annotations

from typing import Any

from .client import HTTPClient


class DerivativesAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def equity_live(self, index: str = "top20_contracts", csv: bool = False, value_format: str = "crores") -> Any:
        params: dict[str, Any] = {"index": index}
        if csv:
            params.update({"csv": "true", "selectValFormat": value_format})
            return self.http.text("/api/liveEquity-derivatives", params)
        return self.http.json("/api/liveEquity-derivatives", params)

    def currency(self, index: str) -> Any:
        return self.http.json("/api/currency-derivatives", {"index": index})

    def currency_live(self, index: str = "live_market_currency", key: str = "INR", csv: bool = False) -> Any:
        params: dict[str, Any] = {"index": index, "key": key}
        if csv:
            params.update({"csv": "true", "selectValFormat": "crores"})
            return self.http.text("/api/liveCurrency-derivatives", params)
        return self.http.json("/api/liveCurrency-derivatives", params)

    def commodity(self, type_: str | None = None, csv: bool = False) -> Any:
        params: dict[str, Any] = {}
        if type_:
            params["type"] = type_
        if csv:
            params.update({"csv": "true", "selectValFormat": "crores"})
            return self.http.text("/api/commodity-futures", params)
        return self.http.json("/api/commodity-futures", params)

    def irf(self, index: str = "most_act") -> Any:
        return self.http.json("/api/irf-derivatives", {"index": index})

    def live_irf(self, index: str, key: str | None = None, csv: bool = False) -> Any:
        params: dict[str, Any] = {"index": index}
        if key:
            params["key"] = key
        if csv:
            params.update({"csv": "true", "selectValFormat": "crores"})
            return self.http.text("/api/liveInterest-rate-future", params)
        return self.http.json("/api/liveInterest-rate-future", params)

    def reference_rates(self, index: str = "commodityspotrates") -> Any:
        return self.http.json("/api/refrates", {"index": index})
