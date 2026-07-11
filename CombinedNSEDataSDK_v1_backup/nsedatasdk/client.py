from __future__ import annotations

from typing import Any

from .exceptions import NSEResponseError
from .session import NSESession


class HTTPClient:
    def __init__(self, session: NSESession) -> None:
        self.session = session

    def json(self, endpoint: str, params: dict[str, Any] | None = None) -> Any:
        response = self.session.get(endpoint, params=params)
        try:
            return response.json()
        except ValueError as exc:
            raise NSEResponseError(f"Invalid JSON from {response.url}: {response.text[:500]}") from exc

    def bytes(self, endpoint: str, params: dict[str, Any] | None = None) -> bytes:
        return self.session.get(endpoint, params=params).content

    def text(self, endpoint: str, params: dict[str, Any] | None = None) -> str:
        return self.session.get(endpoint, params=params).text
