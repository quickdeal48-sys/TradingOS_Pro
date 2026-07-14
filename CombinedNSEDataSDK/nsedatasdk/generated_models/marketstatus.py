from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel, field_validator
from nsedatasdk.utils.datetime_parser import (
    parse_nse_date,
    parse_nse_datetime,
)

"""Generated from /api/marketStatus samples."""

class MarketStatusResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    market_state: list[MarketStatusResponseMarketStateItem] = Field(..., alias='marketState')
    marketcap: MarketStatusResponseMarketcap = Field(...)
    indicativenifty50: MarketStatusResponseIndicativenifty50 = Field(...)
    giftnifty: MarketStatusResponseGiftnifty = Field(...)


class MarketStatusResponseGiftnifty(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    contractstraded: int = Field(..., alias='CONTRACTSTRADED')
    daychange: int = Field(..., alias='DAYCHANGE')
    expirydate: date = Field(..., alias='EXPIRYDATE')
    instrumenttype: str = Field(..., alias='INSTRUMENTTYPE')
    lastprice: float = Field(..., alias='LASTPRICE')
    optiontype: str = Field(..., alias='OPTIONTYPE')
    perchange: float = Field(..., alias='PERCHANGE')
    strikeprice: int = Field(..., alias='STRIKEPRICE')
    symbol: str = Field(..., alias='SYMBOL')
    timestmp: datetime = Field(..., alias='TIMESTMP')
    id: str = Field(...)

    @field_validator('expirydate', mode='before')
    @classmethod
    def _parse_expirydate(cls, v):
        return parse_nse_date(v)

    @field_validator('timestmp', mode='before')
    @classmethod
    def _parse_timestmp(cls, v):
        return parse_nse_datetime(v)




class MarketStatusResponseIndicativenifty50(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    change: float = Field(...)
    closing_value: float = Field(..., alias='closingValue')
    date_time: datetime = Field(..., alias='dateTime')
    final_closing_value: float = Field(..., alias='finalClosingValue')
    index_last: Any | None = Field(None, alias='indexLast')
    index_name: str = Field(..., alias='indexName')
    index_perc_change: Any | None = Field(None, alias='indexPercChange')
    index_time_val: Any | None = Field(None, alias='indexTimeVal')
    indicative_time: Any | None = Field(None, alias='indicativeTime')
    per_change: float = Field(..., alias='perChange')
    status: str = Field(...)

    @field_validator('date_time', mode='before')
    @classmethod
    def _parse_date_time(cls, v):
        return parse_nse_datetime(v)




class MarketStatusResponseMarketcap(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    time_stamp: date = Field(..., alias='timeStamp')
    market_capin_trdollars: float = Field(..., alias='marketCapinTRDollars')
    market_capin_laccrrupees: float = Field(..., alias='marketCapinLACCRRupees')
    market_capin_crrupees: float = Field(..., alias='marketCapinCRRupees')
    market_capin_crrupees_formatted: str = Field(..., alias='marketCapinCRRupeesFormatted')
    market_capin_laccrrupees_formatted: str = Field(..., alias='marketCapinLACCRRupeesFormatted')
    underlying: str = Field(...)

    @field_validator('time_stamp', mode='before')
    @classmethod
    def _parse_time_stamp(cls, v):
        return parse_nse_date(v)




class MarketStatusResponseMarketStateItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    variation: float | str = Field(...)
    underlying: str | None = Field(None)
    trade_date_formatted: datetime | None = Field(None, alias='tradeDateFormatted')
    last: float | str = Field(...)
    trade_date: date | datetime = Field(..., alias='tradeDate')
    market: str = Field(...)
    slickclass: str | None = Field(None)
    percent_change: float | str = Field(..., alias='percentChange')
    updated_time: datetime | None = Field(None)
    index: str = Field(...)
    market_status: str = Field(..., alias='marketStatus')
    market_status_message: str = Field(..., alias='marketStatusMessage')
    expiry_date: date | None = Field(None, alias='expiryDate')

    @field_validator('trade_date_formatted', mode='before')
    @classmethod
    def _parse_trade_date_formatted(cls, v):
        return parse_nse_datetime(v)

    @field_validator('trade_date', mode='before')
    @classmethod
    def _parse_trade_date(cls, v):
        return parse_nse_datetime(v)

    @field_validator('updated_time', mode='before')
    @classmethod
    def _parse_updated_time(cls, v):
        return parse_nse_datetime(v)

    @field_validator('expiry_date', mode='before')
    @classmethod
    def _parse_expiry_date(cls, v):
        return parse_nse_date(v)



