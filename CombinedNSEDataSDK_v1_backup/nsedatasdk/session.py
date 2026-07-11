from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import Any

import requests

from .exceptions import NSEHTTPError


@dataclass(slots=True)
class RetryPolicy:
    attempts: int = 3
    backoff_seconds: float = 1.5
    retry_statuses: tuple[int, ...] = (401, 403, 429, 500, 502, 503, 504)


class NSESession:
    BASE_URL = "https://www.nseindia.com"

    def __init__(
        self,
        timeout: float = 30.0,
        retry_policy: RetryPolicy | None = None,
        user_agent: str | None = None,
    ) -> None:
        self.timeout = timeout
        self.retry_policy = retry_policy or RetryPolicy()
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": user_agent
                or "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                   "AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/150.0.0.0 Safari/537.36",
                "Accept": "application/json,text/plain,*/*",
                "Accept-Language": "en-GB,en;q=0.9",
                "Cache-Control": "no-cache",
                "Pragma": "no-cache",
                "Referer": "https://www.nseindia.com/",
                "Connection": "keep-alive",
            }
        )
        self._warmed = False

    def warm_up(self, force: bool = False) -> None:
        if self._warmed and not force:
            return
        response = self.session.get(self.BASE_URL + "/", timeout=self.timeout)
        if response.status_code != 200:
            raise NSEHTTPError(response.status_code, response.url, response.text)
        self._warmed = True

    def request(self, method: str, endpoint: str, **kwargs: Any) -> requests.Response:
        self.warm_up()
        url = endpoint if endpoint.startswith("http") else self.BASE_URL + endpoint
        last_response: requests.Response | None = None
        for attempt in range(1, self.retry_policy.attempts + 1):
            try:
                response = self.session.request(method, url, timeout=self.timeout, **kwargs)
                last_response = response
                if response.status_code < 400:
                    return response
                if response.status_code not in self.retry_policy.retry_statuses:
                    raise NSEHTTPError(response.status_code, response.url, response.text)
            except requests.RequestException:
                if attempt >= self.retry_policy.attempts:
                    raise
            if attempt < self.retry_policy.attempts:
                if last_response is not None and last_response.status_code in (401, 403):
                    self.warm_up(force=True)
                delay = self.retry_policy.backoff_seconds * attempt + random.uniform(0, 0.4)
                time.sleep(delay)
        assert last_response is not None
        raise NSEHTTPError(last_response.status_code, last_response.url, last_response.text)

    def get(self, endpoint: str, params: dict[str, Any] | None = None, **kwargs: Any) -> requests.Response:
        return self.request("GET", endpoint, params=params, **kwargs)
