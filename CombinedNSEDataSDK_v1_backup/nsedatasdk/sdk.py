from __future__ import annotations

from .analysis import AnalysisAPI
from .client import HTTPClient
from .derivatives import DerivativesAPI
from .historical import HistoricalAPI
from .market import MarketAPI
from .options import OptionsAPI
from .reference import ReferenceAPI
from .reports import ReportsAPI
from .session import NSESession, RetryPolicy
from .snapshots import SnapshotAPI


class NSEDataSDK:
    def __init__(self, timeout: float = 30.0, retry_policy: RetryPolicy | None = None) -> None:
        self.session = NSESession(timeout=timeout, retry_policy=retry_policy)
        self.http = HTTPClient(self.session)
        self.market = MarketAPI(self.http)
        self.options = OptionsAPI(self.http)
        self.historical = HistoricalAPI(self.http)
        self.analysis = AnalysisAPI(self.http)
        self.snapshots = SnapshotAPI(self.http)
        self.derivatives = DerivativesAPI(self.http)
        self.reports = ReportsAPI(self.http)
        self.reference = ReferenceAPI(self.http)
