"""
Market Status Information Asset loader.
"""

from __future__ import annotations

import logging

from typing import Any

from nsedatasdk.generated_models.marketstatus import (
    MarketStatusResponse,
)

from .base import BaseLoader

logger = logging.getLogger(__name__)


class MarketStatusLoader(BaseLoader):
    """
    Loader for the NSE /api/marketStatus endpoint.
    """

    def can_load(self, endpoint: str) -> bool:
        return endpoint == "/api/marketStatus"

    def table_name(self) -> str:
        return "market_status"

    def parse(
        self,
        payload: dict[str, Any],
        metadata: dict[str, Any],
    ) -> list[dict[str, Any]]:
        """
        Validate Market Status payload.

        Transformation into database rows
        will be implemented next.
        """

        model = MarketStatusResponse.model_validate(payload)

        logger.info(
            "Validated Market Status payload with %d market states.",
            len(model.market_state),
        )

        raise NotImplementedError(
            "Database transformation not implemented yet."
        )

