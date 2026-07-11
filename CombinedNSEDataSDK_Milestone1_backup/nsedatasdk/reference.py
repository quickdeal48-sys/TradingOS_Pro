from __future__ import annotations

from typing import Any

from .client import HTTPClient


class ReferenceAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def all_cd_symbols(self) -> Any:
        return self.http.json("/api/all-cd-symbols")

    def financial_years(self) -> Any:
        return self.http.json("/api/financial-year-monthlyStats")

    def financial_monthly_stats(self, from_date: str, to_date: str) -> Any:
        return self.http.json("/api/financial-monthlyStats", {"from_date": from_date, "to_date": to_date})

    def event_notifications(self) -> Any:
        return self.http.json("/api/eventnotification")

    def regulatory_status(self) -> Any:
        return self.http.json("/api/regulatorymodulestatus")

    def notes(self, page_url: str) -> str:
        return self.http.text("/api/getNotes20", {"url": page_url})
