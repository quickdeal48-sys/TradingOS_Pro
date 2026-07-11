from __future__ import annotations

from typing import Any

from .client import HTTPClient


class OptionsAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def contract_info(self, symbol: str) -> dict[str, Any]:
        return self.http.json("/api/option-chain-contract-info", {"symbol": symbol})

    def chain(
        self,
        symbol: str,
        market_type: str = "Indices",
        expiry: str | None = None,
        strike: float | int | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {"type": market_type, "symbol": symbol}
        if expiry:
            params["expiry"] = expiry
        if strike is not None:
            params["strike"] = strike
        return self.http.json("/api/option-chain-v3", params)

    def currency_chain(self, symbol: str = "USDINR") -> dict[str, Any]:
        return self.http.json("/api/option-chain-currency", {"symbol": symbol})
