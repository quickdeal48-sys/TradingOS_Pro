from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/financial-year-monthlyStats samples."""

class FinancialYearMonthlyStatsResponse(RootModel[list[FinancialYearMonthlyStatsResponseItem]]):
    root: list[FinancialYearMonthlyStatsResponseItem]


class FinancialYearMonthlyStatsResponseItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    to_date: str = Field(...)
    from_date: str = Field(...)

