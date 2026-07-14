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

        rows = []

        for state in model.market_state:

            rows.append(
                {
                    "market": state.market,
                    "market_index": state.index,
                    "market_status": state.market_status,
                    "market_status_message": state.market_status_message,
                    "trade_date": state.trade_date,
                    "last": state.last,
                    "variation": state.variation,
                    "percent_change": state.percent_change,
                    "underlying": state.underlying,
                    "updated_time": state.updated_time,
                    "expiry_date": state.expiry_date,
                }
            )

        return rows



