from __future__ import annotations

from typing import Any

from .cache import JSONDiskCache
from .config import SDKConfig
from .exceptions import NSEResponseError
from .logging_utils import get_logger
from .session import NSESession


class HTTPClient:
    """Single HTTP gateway used by all endpoint modules."""

    def __init__(self, session: NSESession, config: SDKConfig | None = None) -> None:
        self.session = session
        self.config = config or session.config
        self.logger = get_logger("client")
        self.cache = (
            JSONDiskCache(self.config.cache_dir, self.config.cache_ttl_seconds)
            if self.config.cache_enabled
            else None
        )

    def json(
        self,
        endpoint: str,
        params: dict[str, Any] | None = None,
        *,
        use_cache: bool | None = None,
    ) -> Any:
        cache_allowed = self.cache is not None if use_cache is None else use_cache and self.cache is not None
        cache_key = self.cache.make_key(endpoint, params) if cache_allowed and self.cache else None
        if cache_key and self.cache:
            cached = self.cache.get(cache_key)
            if cached is not None:
                self.logger.debug("cache_hit endpoint=%s", endpoint)
                return cached

        response = self.session.get(endpoint, params=params)
        try:
            data = response.json()
        except ValueError as exc:
            content_type = response.headers.get("content-type", "")
            raise NSEResponseError(
                f"Invalid JSON from {response.url}; content-type={content_type}; "
                f"body={response.text[:500]}"
            ) from exc

        if cache_key and self.cache:
            self.cache.set(cache_key, data)
        return data

    def bytes(self, endpoint: str, params: dict[str, Any] | None = None) -> bytes:
        return self.session.get(endpoint, params=params).content

    def text(self, endpoint: str, params: dict[str, Any] | None = None) -> str:
        return self.session.get(endpoint, params=params).text

    def clear_cache(self) -> int:
        return self.cache.clear() if self.cache else 0
