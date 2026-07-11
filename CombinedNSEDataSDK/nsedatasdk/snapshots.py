from __future__ import annotations

from typing import Any

from .client import HTTPClient


KNOWN_MODES = (
    "contracts", "options", "oi", "futures",
    "calls-index-vol", "calls-index-val", "puts-index-vol", "puts-index-val",
    "calls-stocks-vol", "calls-stocks-val", "puts-stocks-vol", "puts-stocks-val",
)


class SnapshotAPI:
    def __init__(self, http: HTTPClient) -> None:
        self.http = http

    def derivatives(self, index: str = "contracts", limit: int | None = 20) -> dict[str, Any]:
        params: dict[str, Any] = {"index": index}
        if limit is not None:
            params["limit"] = limit
        return self.http.json("/api/snapshot-derivatives-equity", params)
