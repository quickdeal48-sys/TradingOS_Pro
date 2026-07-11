from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/financial-monthlyStats samples."""

class FinancialMonthlyStatsResponse(RootModel[list[FinancialMonthlyStatsResponseItem]]):
    root: list[FinancialMonthlyStatsResponseItem]


class FinancialMonthlyStatsResponseItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    st_mtm: str = Field(..., alias='st_Mtm')
    st_final: str = Field(..., alias='st_Final')
    st_premium: str = Field(..., alias='st_Premium')
    st_date: str = Field(...)
    st_total: str = Field(..., alias='st_Total')
    st_excercise: str = Field(..., alias='st_Excercise')

