from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/option-chain-contract-info samples."""

class OptionChainContractInfoResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    expiry_dates: list[date] = Field(..., alias='expiryDates')
    strike_price: list[str] = Field(..., alias='strikePrice')

