# NSE Endpoint Intelligence Report

Version: **1.5.0**

Endpoints profiled: **43**

## Stability summary

- Stable: 23
- Generally stable: 19
- Experimental: 1
- Fragile: 0

## Endpoint matrix

| Category | Endpoint | Calls | Success | Stability | Cache | Session |
|---|---|---:|---:|---:|---:|---|
| analysis | `/api/live-analysis-most-active-underlying` | 5 | 100.0% | 91.9 (stable) | 30s | referer_recommended |
| analysis | `/api/live-analysis-oi-spurts-contracts` | 1 | 100.0% | 87.7 (generally_stable) | 30s | standard_session |
| analysis | `/api/live-analysis-oi-spurts-underlyings` | 1 | 100.0% | 87.7 (generally_stable) | 30s | standard_session |
| analysis | `/api/snapshot-derivatives-equity` | 15 | 100.0% | 95.6 (stable) | 30s | referer_recommended |
| derivatives | `/api/commodity-futures` | 5 | 100.0% | 91.9 (stable) | 300s | referer_recommended |
| derivatives | `/api/currency-derivatives` | 3 | 100.0% | 90.3 (stable) | 300s | referer_recommended |
| derivatives | `/api/irf-derivatives` | 3 | 100.0% | 90.3 (stable) | 300s | referer_recommended |
| derivatives | `/api/liveCurrency-derivatives` | 2 | 100.0% | 89.2 (generally_stable) | 300s | standard_session |
| derivatives | `/api/liveEquity-derivatives` | 2 | 100.0% | 89.2 (generally_stable) | 300s | standard_session |
| historical | `/api/historical-spot-price` | 2 | 100.0% | 89.2 (generally_stable) | 86400s | standard_session |
| historical | `/api/historical-spot-price-master` | 1 | 100.0% | 87.7 (generally_stable) | 86400s | standard_session |
| historical | `/api/historicalOR/monthly-sett-stats-data` | 2 | 100.0% | 89.2 (generally_stable) | 86400s | standard_session |
| historical | `/api/historicalOR/monthly-sett-stats-year` | 1 | 100.0% | 87.7 (generally_stable) | 86400s | standard_session |
| market | `/api/allMarketStatus` | 6 | 100.0% | 92.5 (stable) | 5s | referer_recommended |
| market | `/api/marketStatus` | 252 | 99.6% | 79.8 (generally_stable) | 5s | referer_recommended |
| market | `/api/master-quote` | 5 | 100.0% | 91.9 (stable) | 30s | referer_recommended |
| market | `/api/refrates` | 1 | 100.0% | 87.7 (generally_stable) | 300s | standard_session |
| option | `/api/option-chain-contract-info` | 13 | 100.0% | 95.1 (stable) | 30s | referer_recommended |
| option | `/api/option-chain-currency` | 6 | 100.0% | 92.5 (stable) | 30s | standard_session |
| option | `/api/option-chain-v3` | 15 | 100.0% | 95.6 (stable) | 30s | referer_recommended |
| other | `/api/all-upcoming-issues` | 3 | 100.0% | 90.3 (stable) | 300s | standard_session |
| other | `/api/financial-monthlyStats` | 5 | 100.0% | 91.9 (stable) | 86400s | referer_recommended |
| other | `/api/financial-year-monthlyStats` | 2 | 100.0% | 89.2 (generally_stable) | 86400s | referer_recommended |
| other | `/api/live-ofs-active-issues` | 4 | 100.0% | 91.2 (stable) | 300s | standard_session |
| other | `/api/live-ofs-past-issues` | 3 | 100.0% | 90.3 (stable) | 300s | standard_session |
| other | `/api/liveInterest-rate-future` | 9 | 100.0% | 93.8 (stable) | 300s | standard_session |
| other | `/api/liveIppActive-issues` | 1 | 100.0% | 87.7 (generally_stable) | 300s | standard_session |
| other | `/api/liveIppPast-issues` | 1 | 100.0% | 87.7 (generally_stable) | 300s | standard_session |
| other | `/api/lwf` | 1 | 100.0% | 87.7 (generally_stable) | 300s | standard_session |
| other | `/api/ncbgsec-pastissues` | 1 | 100.0% | 87.7 (generally_stable) | 300s | standard_session |
| other | `/api/noncompbid-issue` | 2 | 100.0% | 89.2 (generally_stable) | 300s | standard_session |
| other | `/api/zczp-active-issue` | 2 | 100.0% | 89.2 (generally_stable) | 300s | standard_session |
| preopen | `/api/chart-databyindex-preopen` | 1 | 100.0% | 87.7 (generally_stable) | 300s | standard_session |
| preopen | `/api/market-data-pre-open-fno` | 5 | 100.0% | 91.9 (stable) | 30s | standard_session |
| reference | `/api/all-cd-symbols` | 1 | 100.0% | 87.7 (generally_stable) | 86400s | standard_session |
| reference | `/api/eventnotification` | 56 | 100.0% | 100.0 (stable) | 86400s | referer_recommended |
| reference | `/api/getNotes20` | 48 | 100.0% | 99.9 (stable) | 86400s | referer_recommended |
| reference | `/api/regulatorymodulestatus` | 56 | 100.0% | 100.0 (stable) | 86400s | referer_recommended |
| reports | `/api/daily-reports` | 72 | 100.0% | 100.0 (stable) | 3600s | referer_recommended |
| reports | `/api/merged-daily-reports` | 216 | 100.0% | 100.0 (stable) | 3600s | referer_recommended |
| reports | `/api/monthly-reports` | 54 | 100.0% | 100.0 (stable) | 86400s | referer_recommended |
| reports | `/api/reports` | 42 | 38.1% | 60.4 (experimental) | 3600s | referer_recommended |
| reports | `/api/zipem` | 13 | 100.0% | 95.1 (stable) | 3600s | referer_recommended |
