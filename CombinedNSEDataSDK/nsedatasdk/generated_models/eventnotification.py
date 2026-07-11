from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/eventnotification samples."""

class EventnotificationResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    data: list[EventnotificationResponseDataItem] = Field(...)
    response_code: int = Field(..., alias='responseCode')
    message: str = Field(...)
    success: bool = Field(...)


class EventnotificationResponseDataItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    event_date_label: str = Field(..., alias='EVENT_DATE_LABEL')
    event_end_timestamp: datetime = Field(..., alias='EVENT_END_TIMESTAMP')
    event_date: datetime = Field(..., alias='EVENT_DATE')
    slug_url: str = Field(..., alias='SLUG_URL')
    event_start_timestamp: datetime = Field(..., alias='EVENT_START_TIMESTAMP')
    id: int = Field(..., alias='ID')
    thumbnail_url: str = Field(..., alias='THUMBNAIL_URL')
    category_name: str = Field(..., alias='CATEGORY_NAME')
    title: str = Field(..., alias='TITLE')

