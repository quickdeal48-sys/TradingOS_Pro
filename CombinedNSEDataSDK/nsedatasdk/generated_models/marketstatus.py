from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/marketStatus samples."""

class MarketStatusResponse(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    marketcap: MarketStatusResponseMarketcap = Field(...)
    market_state: list[MarketStatusResponseMarketStateItem] = Field(..., alias='marketState')
    indicativenifty50: MarketStatusResponseIndicativenifty50 = Field(...)
    giftnifty: MarketStatusResponseGiftnifty = Field(...)


class MarketStatusResponseGiftnifty(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    expirydate: date = Field(..., alias='EXPIRYDATE')
    lastprice: float = Field(..., alias='LASTPRICE')
    optiontype: str = Field(..., alias='OPTIONTYPE')
    strikeprice: int = Field(..., alias='STRIKEPRICE')
    symbol: str = Field(..., alias='SYMBOL')
    perchange: float = Field(..., alias='PERCHANGE')
    timestmp: datetime = Field(..., alias='TIMESTMP')
    id: str = Field(...)
    instrumenttype: str = Field(..., alias='INSTRUMENTTYPE')
    daychange: float = Field(..., alias='DAYCHANGE')
    contractstraded: int = Field(..., alias='CONTRACTSTRADED')


class MarketStatusResponseIndicativenifty50(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    index_last: Any | None = Field(None, alias='indexLast')
    index_time_val: Any | None = Field(None, alias='indexTimeVal')
    date_time: datetime = Field(..., alias='dateTime')
    status: str = Field(...)
    change: float = Field(...)
    closing_value: float = Field(..., alias='closingValue')
    final_closing_value: float = Field(..., alias='finalClosingValue')
    indicative_time: Any | None = Field(None, alias='indicativeTime')
    index_name: str = Field(..., alias='indexName')
    per_change: float = Field(..., alias='perChange')
    index_perc_change: Any | None = Field(None, alias='indexPercChange')


class MarketStatusResponseMarketStateItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    market_status: str = Field(..., alias='marketStatus')
    trade_date: date | datetime = Field(..., alias='tradeDate')
    index: str = Field(...)
    variation: float | str = Field(...)
    market_status_message: str = Field(..., alias='marketStatusMessage')
    slickclass: str | None = Field(None)
    last: float | str = Field(...)
    trade_date_formatted: datetime | None = Field(None, alias='tradeDateFormatted')
    underlying: str | None = Field(None)
    percent_change: float | str = Field(..., alias='percentChange')
    updated_time: datetime | None = Field(None)
    expiry_date: date | None = Field(None, alias='expiryDate')
    market: str = Field(...)


class MarketStatusResponseMarketcap(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    market_capin_laccrrupees_formatted: str = Field(..., alias='marketCapinLACCRRupeesFormatted')
    time_stamp: date = Field(..., alias='timeStamp')
    underlying: str = Field(...)
    market_capin_crrupees: float = Field(..., alias='marketCapinCRRupees')
    market_capin_crrupees_formatted: str = Field(..., alias='marketCapinCRRupeesFormatted')
    market_capin_trdollars: float = Field(..., alias='marketCapinTRDollars')
    market_capin_laccrrupees: float = Field(..., alias='marketCapinLACCRRupees')

