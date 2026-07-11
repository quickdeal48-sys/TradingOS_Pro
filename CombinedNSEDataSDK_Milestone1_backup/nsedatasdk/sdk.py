from __future__ import annotations

from .analysis import AnalysisAPI
from .client import HTTPClient
from .config import SDKConfig
from .derivatives import DerivativesAPI
from .historical import HistoricalAPI
from .logging_utils import configure_logging
from .market import MarketAPI
from .options import OptionsAPI
from .reference import ReferenceAPI
from .reports import ReportsAPI
from .session import NSESession, RetryPolicy
from .snapshots import SnapshotAPI


class NSEDataSDK:
    """Top-level facade for all NSEDataSDK modules."""

    def __init__(
        self,
        timeout: float | None = None,
        retry_policy: RetryPolicy | None = None,
        config: SDKConfig | None = None,
    ) -> None:
        self.config = config or SDKConfig.from_env()
        if timeout is not None:
            self.config.timeout_seconds = timeout
        configure_logging(self.config.log_level, self.config.log_file)

        self.session = NSESession(config=self.config, retry_policy=retry_policy)
        self.http = HTTPClient(self.session, config=self.config)
        self.market = MarketAPI(self.http)
        self.options = OptionsAPI(self.http)
        self.historical = HistoricalAPI(self.http)
        self.analysis = AnalysisAPI(self.http)
        self.snapshots = SnapshotAPI(self.http)
        self.derivatives = DerivativesAPI(self.http)
        self.reports = ReportsAPI(self.http)
        self.reference = ReferenceAPI(self.http)

    def health_check(self) -> dict[str, object]:
        data = self.market.status()
        return {
            "ok": isinstance(data, dict),
            "session_warm": self.session.is_warm,
            "top_level_keys": sorted(data.keys()) if isinstance(data, dict) else [],
        }

    def close(self) -> None:
        self.session.close()

    def __enter__(self) -> "NSEDataSDK":
        return self

    def __exit__(self, exc_type: object, exc: object, tb: object) -> None:
        self.close()
