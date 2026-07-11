from __future__ import annotations

from typing import Any

from .client import HTTPClient


class HistoricalAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def fo_cpv(self, **params: Any) -> dict[str, Any]:
        return self.http.json("/api/historicalOR/foCPV", params)

    def derivatives(
        self,
        *,
        from_date: str,
        to_date: str,
        instrument_type: str,
        symbol: str,
        expiry_date: str | None = None,
        option_type: str | None = None,
        strike_price: float | int | str | None = None,
    ) -> dict[str, Any]:
        params: dict[str, Any] = {
            "from": from_date,
            "to": to_date,
            "instrumentType": instrument_type,
            "symbol": symbol,
        }
        if expiry_date:
            params["expiryDate"] = expiry_date
        if option_type:
            params["optionType"] = option_type
        if strike_price is not None:
            params["strikePrice"] = f"{float(strike_price):.2f}"
        return self.http.json("/api/historical/fo/derivatives", params)

    def spot_price(self, from_date: str, to_date: str, symbol: str = "") -> dict[str, Any]:
        return self.http.json(
            "/api/historical-spot-price",
            {"symbol": symbol, "fromDate": from_date, "toDate": to_date},
        )

    def spot_price_master(self) -> Any:
        return self.http.json("/api/historical-spot-price-master")

    def settlement_years(self) -> Any:
        return self.http.json("/api/historicalOR/monthly-sett-stats-year")

    def monthly_settlement(self, financial_year: str) -> Any:
        return self.http.json("/api/historicalOR/monthly-sett-stats-data", {"finYear": financial_year})
