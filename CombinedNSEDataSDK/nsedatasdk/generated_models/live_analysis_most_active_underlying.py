from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/live-analysis-most-active-underlying samples."""

class AnalysisMostActiveUnderlyingResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    data: list[AnalysisMostActiveUnderlyingResponseDataItem] = Field(...)
    timestamp: datetime = Field(...)


class AnalysisMostActiveUnderlyingResponseDataItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    symbol: str = Field(...)
    tot_turnover: float = Field(..., alias='totTurnover')
    opt_volume: int = Field(..., alias='optVolume')
    tot_volume: int = Field(..., alias='totVolume')
    opt_turnover: float = Field(..., alias='optTurnover')
    underlying: float = Field(...)
    latest_oi: int = Field(..., alias='latestOI')
    fut_volume: int = Field(..., alias='futVolume')
    fut_turnover: float = Field(..., alias='futTurnover')
    pre_turnover: float = Field(..., alias='preTurnover')

