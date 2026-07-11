from __future__ import annotations

import random
import threading
import time
from dataclasses import dataclass
from typing import Any
from urllib.parse import urljoin

import requests

from .config import SDKConfig
from .exceptions import NSEConnectionError, NSEHTTPError
from .logging_utils import get_logger


@dataclass(slots=True)
class RetryPolicy:
    attempts: int = 3
    backoff_seconds: float = 1.5
    retry_statuses: tuple[int, ...] = (401, 403, 408, 425, 429, 500, 502, 503, 504)


class NSESession:
    """Thread-safe browser-like requests session with warm-up and retries."""

    def __init__(
        self,
        config: SDKConfig | None = None,
        timeout: float | None = None,
        retry_policy: RetryPolicy | None = None,
        user_agent: str | None = None,
    ) -> None:
        self.config = config or SDKConfig.from_env()
        if timeout is not None:
            self.config.timeout_seconds = timeout
        if user_agent is not None:
            self.config.user_agent = user_agent

        self.retry_policy = retry_policy or RetryPolicy(
            attempts=self.config.retry_attempts,
            backoff_seconds=self.config.retry_backoff_seconds,
        )
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": self.config.user_agent,
                "Accept": "application/json,text/plain,*/*",
                "Accept-Language": "en-GB,en;q=0.9",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "Referer": self.config.base_url + "/",
                "Connection": "keep-alive",
            }
        )
        self._logger = get_logger("session")
        self._lock = threading.RLock()
        self._warmed_at = 0.0
        self._last_request_at = 0.0

    @property
    def is_warm(self) -> bool:
        return self._warmed_at > 0 and (
            time.monotonic() - self._warmed_at < self.config.session_max_age_seconds
        )

    def warm_up(self, force: bool = False) -> None:
        with self._lock:
            if self.is_warm and not force:
                return
            url = urljoin(self.config.base_url + "/", self.config.homepage_path.lstrip("/"))
            started = time.perf_counter()
            try:
                response = self.session.get(
                    url,
                    timeout=(self.config.connect_timeout_seconds, self.config.timeout_seconds),
                    verify=self.config.verify_tls,
                )
            except requests.RequestException as exc:
                raise NSEConnectionError(f"Unable to warm NSE session: {exc}") from exc
            elapsed_ms = (time.perf_counter() - started) * 1000
            self._logger.info("warm_up status=%s elapsed_ms=%.0f", response.status_code, elapsed_ms)
            if response.status_code != 200:
                raise NSEHTTPError(response.status_code, response.url, response.text)
            self._warmed_at = time.monotonic()

    def _throttle(self) -> None:
        interval = self.config.min_request_interval_seconds
        if interval <= 0:
            return
        elapsed = time.monotonic() - self._last_request_at
        if elapsed < interval:
            time.sleep(interval - elapsed)

    def request(self, method: str, endpoint: str, **kwargs: Any) -> requests.Response:
        self.warm_up()
        url = endpoint if endpoint.startswith("http") else urljoin(self.config.base_url + "/", endpoint.lstrip("/"))
        last_response: requests.Response | None = None
        last_error: Exception | None = None

        for attempt in range(1, self.retry_policy.attempts + 1):
            self._throttle()
            started = time.perf_counter()
            try:
                response = self.session.request(
                    method,
                    url,
                    timeout=(self.config.connect_timeout_seconds, self.config.timeout_seconds),
                    verify=self.config.verify_tls,
                    **kwargs,
                )
                self._last_request_at = time.monotonic()
                last_response = response
                elapsed_ms = (time.perf_counter() - started) * 1000
                self._logger.info(
                    "%s %s status=%s attempt=%s elapsed_ms=%.0f",
                    method.upper(), response.url, response.status_code, attempt, elapsed_ms,
                )
                if response.status_code < 400:
                    return response
                if response.status_code not in self.retry_policy.retry_statuses:
                    raise NSEHTTPError(response.status_code, response.url, response.text)
                last_error = NSEHTTPError(response.status_code, response.url, response.text)
            except requests.RequestException as exc:
                last_error = exc
                self._logger.warning("%s %s attempt=%s error=%s", method.upper(), url, attempt, exc)

            if attempt < self.retry_policy.attempts:
                if last_response is not None and last_response.status_code in (401, 403, 429):
                    self.warm_up(force=True)
                delay = self.retry_policy.backoff_seconds * (2 ** (attempt - 1)) + random.uniform(0, 0.35)
                time.sleep(delay)

        if last_response is not None:
            raise NSEHTTPError(last_response.status_code, last_response.url, last_response.text)
        raise NSEConnectionError(f"Failed after {self.retry_policy.attempts} attempts: {url}: {last_error}")

    def get(self, endpoint: str, params: dict[str, Any] | None = None, **kwargs: Any) -> requests.Response:
        return self.request("GET", endpoint, params=params, **kwargs)

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "NSESession":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()
