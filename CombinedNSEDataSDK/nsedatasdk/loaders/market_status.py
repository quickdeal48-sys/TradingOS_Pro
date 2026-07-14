"""
Market Status Information Asset loader.
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
import logging
from typing import Any

from nsedatasdk.generated_models.marketstatus import (
    MarketStatusResponse,
)

from .base import BaseLoader

logger = logging.getLogger(__name__)


def to_decimal(value: Any) -> Decimal | None:
    """
    Convert NSE numeric values to Decimal.
    """

    if value in ("", None):
        return None

    return Decimal(str(value))


def to_datetime(value: Any) -> datetime | None:
    """
    Convert NSE date/time strings to datetime.
    """

    if value in ("", None):
        return None

    if isinstance(value, datetime):
        return value


    formats = (
        "%d-%b-%Y %H:%M",
        "%d-%b-%Y",
    )

    for fmt in formats:
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass

    logger.warning(
        "Unable to parse datetime value: %r",
        value,
    )

    return None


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

        model = MarketStatusResponse.model_validate(payload)

        logger.info(
            "Validated Market Status payload with %d market states.",
            len(model.market_state),
        )

        rows: list[dict[str, Any]] = []

        for state in model.market_state:

            rows.append(
                {
                    "market": state.market,
                    "market_index": state.index,
                    "market_status": state.market_status,
                    "market_status_message": state.market_status_message,
                    "trade_date": to_datetime(state.trade_date),
                    "last": to_decimal(state.last),
                    "variation": to_decimal(state.variation),
                    "percent_change": to_decimal(state.percent_change),
                    "underlying": state.underlying,
                    "updated_time": to_datetime(state.updated_time),
                    "expiry_date": state.expiry_date,
                }
            )

        return rows



