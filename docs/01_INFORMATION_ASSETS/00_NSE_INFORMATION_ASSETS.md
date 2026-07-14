# NSE Information Assets

> Generated automatically from endpoint intelligence.
> Do not edit generated endpoint tables manually.

- Registry version: `1.5.0`
- Total endpoints: **43**
- Categories: **11**
- Source: `CombinedNSEDataSDK/docs/endpoint_intelligence/endpoint_intelligence.json`

## Information Asset Summary

| Information Asset | Endpoint Count |
|---|---:|
| Commodity Derivatives | 1 endpoint(s) |
| Currency Derivatives | 2 endpoint(s) |
| Derivatives Snapshot | 1 endpoint(s) |
| Equity Derivatives | 1 endpoint(s) |
| Historical Spot | 2 endpoint(s) |
| Interest Rate Futures | 2 endpoint(s) |
| Market Status | 2 endpoint(s) |
| Most Active | 1 endpoint(s) |
| OI Spurts | 2 endpoint(s) |
| Option Chain | 3 endpoint(s) |
| Reports | 5 endpoint(s) |

## IA-001 : Commodity Derivatives

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/commodity-futures` | periodic | 300 | stable | `CommodityFuturesResponse` |

## IA-002 : Currency Derivatives

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/currency-derivatives` | periodic | 300 | stable | `CurrencyDerivativesResponse` |
| `/api/liveCurrency-derivatives` | periodic | 300 | generally_stable | `LivecurrencyDerivativesResponse` |

## IA-003 : Derivatives Snapshot

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/snapshot-derivatives-equity` | live | 30 | stable | `SnapshotDerivativesEquityResponse` |

## IA-004 : Equity Derivatives

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/liveEquity-derivatives` | periodic | 300 | generally_stable | `LiveequityDerivativesResponse` |

## IA-005 : Historical Spot

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/historical-spot-price` | daily | 86400 | generally_stable | `HistoricalSpotPriceResponse` |
| `/api/historical-spot-price-master` | daily | 86400 | generally_stable | `HistoricalSpotPriceMasterResponse` |

## IA-006 : Interest Rate Futures

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/irf-derivatives` | periodic | 300 | stable | `IrfDerivativesResponse` |
| `/api/liveInterest-rate-future` | periodic | 300 | stable | `LiveinterestRateFutureResponse` |

## IA-007 : Market Status

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/allMarketStatus` | live | 5 | stable | `AllmarketstatusResponse` |
| `/api/marketStatus` | live | 5 | generally_stable | `MarketstatusResponse` |

## IA-008 : Most Active

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/live-analysis-most-active-underlying` | live | 30 | stable | `LiveAnalysisMostActiveUnderlyingResponse` |

## IA-009 : OI Spurts

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/live-analysis-oi-spurts-contracts` | live | 30 | generally_stable | `LiveAnalysisOiSpurtsContractsResponse` |
| `/api/live-analysis-oi-spurts-underlyings` | live | 30 | generally_stable | `LiveAnalysisOiSpurtsUnderlyingsResponse` |

## IA-010 : Option Chain

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/option-chain-contract-info` | live | 30 | stable | `OptionChainContractInfoResponse` |
| `/api/option-chain-currency` | live | 30 | stable | `OptionChainCurrencyResponse` |
| `/api/option-chain-v3` | live | 30 | stable | `OptionChainV3Response` |

## IA-011 : Reports

| Endpoint | Cadence | TTL | Stability | Model |
|---|---|---:|---|---|
| `/api/daily-reports` | daily | 3600 | stable | `DailyReportsResponse` |
| `/api/merged-daily-reports` | daily | 3600 | stable | `MergedDailyReportsResponse` |
| `/api/monthly-reports` | daily | 86400 | stable | `MonthlyReportsResponse` |
| `/api/reports` | daily | 3600 | experimental | `ReportsResponse` |
| `/api/zipem` | daily | 3600 | stable | `ZipemResponse` |

## Next Stage

Convert endpoint groups into business-level Information Assets.
