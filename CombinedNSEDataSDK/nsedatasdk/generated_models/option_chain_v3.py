from __future__ import annotations

from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, RootModel

"""Generated from /api/option-chain-v3 samples."""

class OptionChainV3Response(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    filtered: OptionChainV3ResponseFiltered = Field(...)
    records: OptionChainV3ResponseRecords = Field(...)


class OptionChainV3ResponseRecords(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    underlying_value: float = Field(..., alias='underlyingValue')
    strike_prices: list[str] = Field(..., alias='strikePrices')
    data: list[OptionChainV3ResponseRecordsDataItem] = Field(...)
    expiry_dates: list[date] = Field(..., alias='expiryDates')
    timestamp: datetime = Field(...)


class OptionChainV3ResponseRecordsDataItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    strike_price: int = Field(..., alias='strikePrice')
    ce: OptionChainV3ResponseRecordsDataItemCE = Field(..., alias='CE')
    expiry_dates: date = Field(..., alias='expiryDates')
    pe: OptionChainV3ResponseRecordsDataItemPE = Field(..., alias='PE')


class OptionChainV3ResponseRecordsDataItemPE(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    strike_price: int = Field(..., alias='strikePrice')
    total_buy_quantity: int = Field(..., alias='totalBuyQuantity')
    pchange: float = Field(..., alias='PChange')
    buy_quantity1: int = Field(..., alias='buyQuantity1')
    total_traded_volume: int = Field(..., alias='totalTradedVolume')
    expiry_date: str = Field(..., alias='expiryDate')
    implied_volatility: float = Field(..., alias='impliedVolatility')
    pchangein_open_interest: float = Field(..., alias='pchangeinOpenInterest')
    identifier: str = Field(...)
    changein_open_interest: int = Field(..., alias='changeinOpenInterest')
    p_change: float = Field(..., alias='pChange')
    change: float = Field(...)
    underlying_value: float = Field(..., alias='underlyingValue')
    last_price: float = Field(..., alias='lastPrice')
    sell_quantity1: int = Field(..., alias='sellQuantity1')
    underlying: str = Field(...)
    buy_price1: float = Field(..., alias='buyPrice1')
    open_interest: int = Field(..., alias='openInterest')
    sell_price1: float = Field(..., alias='sellPrice1')
    total_sell_quantity: int = Field(..., alias='totalSellQuantity')
    option_type: Any | None = Field(None, alias='optionType')


class OptionChainV3ResponseRecordsDataItemCE(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    strike_price: int = Field(..., alias='strikePrice')
    total_buy_quantity: int = Field(..., alias='totalBuyQuantity')
    pchange: float = Field(..., alias='PChange')
    buy_quantity1: int = Field(..., alias='buyQuantity1')
    total_traded_volume: int = Field(..., alias='totalTradedVolume')
    expiry_date: str = Field(..., alias='expiryDate')
    implied_volatility: float = Field(..., alias='impliedVolatility')
    pchangein_open_interest: float = Field(..., alias='pchangeinOpenInterest')
    identifier: str = Field(...)
    changein_open_interest: int = Field(..., alias='changeinOpenInterest')
    p_change: float = Field(..., alias='pChange')
    change: float = Field(...)
    underlying_value: float = Field(..., alias='underlyingValue')
    last_price: float = Field(..., alias='lastPrice')
    sell_quantity1: int = Field(..., alias='sellQuantity1')
    underlying: str = Field(...)
    buy_price1: float = Field(..., alias='buyPrice1')
    open_interest: int = Field(..., alias='openInterest')
    sell_price1: float = Field(..., alias='sellPrice1')
    total_sell_quantity: int = Field(..., alias='totalSellQuantity')
    option_type: Any | None = Field(None, alias='optionType')


class OptionChainV3ResponseFiltered(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    ce: OptionChainV3ResponseFilteredCE = Field(..., alias='CE')
    pe: OptionChainV3ResponseFilteredPE = Field(..., alias='PE')
    data: list[OptionChainV3ResponseFilteredDataItem] = Field(...)


class OptionChainV3ResponseFilteredDataItem(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    strike_price: int = Field(..., alias='strikePrice')
    ce: OptionChainV3ResponseFilteredDataItemCE = Field(..., alias='CE')
    expiry_dates: date = Field(..., alias='expiryDates')
    pe: OptionChainV3ResponseFilteredDataItemPE = Field(..., alias='PE')


class OptionChainV3ResponseFilteredDataItemPE(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    strike_price: int = Field(..., alias='strikePrice')
    total_buy_quantity: int = Field(..., alias='totalBuyQuantity')
    pchange: float = Field(..., alias='PChange')
    buy_quantity1: int = Field(..., alias='buyQuantity1')
    total_traded_volume: int = Field(..., alias='totalTradedVolume')
    expiry_date: str = Field(..., alias='expiryDate')
    implied_volatility: float = Field(..., alias='impliedVolatility')
    pchangein_open_interest: float = Field(..., alias='pchangeinOpenInterest')
    identifier: str = Field(...)
    changein_open_interest: int = Field(..., alias='changeinOpenInterest')
    p_change: float = Field(..., alias='pChange')
    change: float = Field(...)
    underlying_value: float = Field(..., alias='underlyingValue')
    last_price: float = Field(..., alias='lastPrice')
    sell_quantity1: int = Field(..., alias='sellQuantity1')
    underlying: str = Field(...)
    buy_price1: float = Field(..., alias='buyPrice1')
    open_interest: int = Field(..., alias='openInterest')
    sell_price1: float = Field(..., alias='sellPrice1')
    total_sell_quantity: int = Field(..., alias='totalSellQuantity')
    option_type: Any | None = Field(None, alias='optionType')


class OptionChainV3ResponseFilteredDataItemCE(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    strike_price: int = Field(..., alias='strikePrice')
    total_buy_quantity: int = Field(..., alias='totalBuyQuantity')
    pchange: float = Field(..., alias='PChange')
    buy_quantity1: int = Field(..., alias='buyQuantity1')
    total_traded_volume: int = Field(..., alias='totalTradedVolume')
    expiry_date: str = Field(..., alias='expiryDate')
    implied_volatility: float = Field(..., alias='impliedVolatility')
    pchangein_open_interest: float = Field(..., alias='pchangeinOpenInterest')
    identifier: str = Field(...)
    changein_open_interest: int = Field(..., alias='changeinOpenInterest')
    p_change: float = Field(..., alias='pChange')
    change: float = Field(...)
    underlying_value: float = Field(..., alias='underlyingValue')
    last_price: float = Field(..., alias='lastPrice')
    sell_quantity1: int = Field(..., alias='sellQuantity1')
    underlying: str = Field(...)
    buy_price1: float = Field(..., alias='buyPrice1')
    open_interest: int = Field(..., alias='openInterest')
    sell_price1: float = Field(..., alias='sellPrice1')
    total_sell_quantity: int = Field(..., alias='totalSellQuantity')
    option_type: Any | None = Field(None, alias='optionType')


class OptionChainV3ResponseFilteredPE(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    tot_oi: int = Field(..., alias='totOI')
    tot_vol: int = Field(..., alias='totVol')


class OptionChainV3ResponseFilteredCE(BaseModel):
    model_config = ConfigDict(populate_by_name=True, extra='allow')
    tot_oi: int = Field(..., alias='totOI')
    tot_vol: int = Field(..., alias='totVol')

