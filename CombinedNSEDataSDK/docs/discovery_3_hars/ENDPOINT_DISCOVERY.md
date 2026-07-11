# NSE Endpoint Discovery Report

- Input files: **3**
- HAR files: **3**
- Total requests: **1221**
- NSE requests: **940**
- NSE API requests: **939**
- Unique endpoints: **43**

## Categories

- `analysis`: 4
- `derivatives`: 5
- `historical`: 4
- `market`: 4
- `option`: 3
- `other`: 12
- `preopen`: 2
- `reference`: 4
- `reports`: 5

## Endpoint registry

| Category | Method | Path | Calls | Status | Parameters |
|---|---|---|---:|---|---|
| analysis | GET | `/api/live-analysis-most-active-underlying` | 5 | 200:5 | — |
| analysis | GET | `/api/live-analysis-oi-spurts-contracts` | 1 | 200:1 | — |
| analysis | GET | `/api/live-analysis-oi-spurts-underlyings` | 1 | 200:1 | — |
| analysis | GET | `/api/snapshot-derivatives-equity` | 15 | 200:15 | index, limit |
| derivatives | GET | `/api/commodity-futures` | 5 | 200:5 | csv, selectValFormat, type |
| derivatives | GET | `/api/currency-derivatives` | 3 | 200:3 | index |
| derivatives | GET | `/api/irf-derivatives` | 3 | 200:3 | index |
| derivatives | GET | `/api/liveCurrency-derivatives` | 2 | 200:2 | csv, index, key, selectValFormat |
| derivatives | GET | `/api/liveEquity-derivatives` | 2 | 200:2 | csv, index, selectValFormat |
| historical | GET | `/api/historical-spot-price` | 2 | 200:2 | fromDate, symbol, toDate |
| historical | GET | `/api/historical-spot-price-master` | 1 | 200:1 | — |
| historical | GET | `/api/historicalOR/monthly-sett-stats-data` | 2 | 200:2 | finYear |
| historical | GET | `/api/historicalOR/monthly-sett-stats-year` | 1 | 200:1 | — |
| market | GET | `/api/allMarketStatus` | 6 | 200:6 | — |
| market | GET | `/api/marketStatus` | 252 | 0:1, 200:251 | — |
| market | GET | `/api/master-quote` | 5 | 200:5 | — |
| market | GET | `/api/refrates` | 1 | 200:1 | index |
| option | GET | `/api/option-chain-contract-info` | 13 | 200:13 | symbol |
| option | GET | `/api/option-chain-currency` | 6 | 200:6 | symbol |
| option | GET | `/api/option-chain-v3` | 15 | 200:15 | expiry, strike, symbol, type |
| other | GET | `/api/all-upcoming-issues` | 3 | 200:3 | category |
| other | GET | `/api/financial-monthlyStats` | 5 | 200:5 | from_date, to_date |
| other | GET | `/api/financial-year-monthlyStats` | 2 | 200:2 | — |
| other | GET | `/api/live-ofs-active-issues` | 4 | 200:4 | — |
| other | GET | `/api/live-ofs-past-issues` | 3 | 200:3 | index |
| other | GET | `/api/liveInterest-rate-future` | 9 | 200:9 | csv, index, key, selectValFormat, type |
| other | GET | `/api/liveIppActive-issues` | 1 | 200:1 | — |
| other | GET | `/api/liveIppPast-issues` | 1 | 200:1 | — |
| other | GET | `/api/lwf` | 1 | 200:1 | type |
| other | GET | `/api/ncbgsec-pastissues` | 1 | 200:1 | index |
| other | GET | `/api/noncompbid-issue` | 2 | 200:2 | index |
| other | GET | `/api/zczp-active-issue` | 2 | 200:2 | — |
| preopen | GET | `/api/chart-databyindex-preopen` | 1 | 200:1 | — |
| preopen | GET | `/api/market-data-pre-open-fno` | 5 | 200:5 | csv, key, selectValFormat |
| reference | GET | `/api/all-cd-symbols` | 1 | 200:1 | — |
| reference | GET | `/api/eventnotification` | 56 | 200:56 | — |
| reference | GET | `/api/getNotes20` | 48 | 200:48 | url |
| reference | GET | `/api/regulatorymodulestatus` | 56 | 200:56 | — |
| reports | GET | `/api/daily-reports` | 72 | 200:72 | key |
| reports | GET | `/api/merged-daily-reports` | 216 | 200:216 | key |
| reports | GET | `/api/monthly-reports` | 54 | 200:54 | key |
| reports | GET | `/api/reports` | 42 | 200:16, 404:26 | archives, date, type |
| reports | GET | `/api/zipem` | 13 | 200:13 | fileURLs, type |
