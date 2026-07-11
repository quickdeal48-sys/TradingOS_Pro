# Combined NSEDataSDK 1.0

A reusable Python client for NSE India website APIs, consolidated from three HAR captures containing 1,221 network requests and 43 unique NSE API paths.

## Install in WSL

```bash
unzip CombinedNSEDataSDK.zip
cd CombinedNSEDataSDK
pip install -e .
```

## Quick test

```bash
python examples/test_core_endpoints.py
```

## Example

```python
from nsedatasdk import NSEDataSDK

sdk = NSEDataSDK()
print(sdk.market.status())
print(sdk.analysis.most_active_underlying())
print(sdk.snapshots.derivatives("contracts", limit=20))
print(sdk.options.chain("NIFTY", "Indices", expiry="14-Jul-2026"))
```

## Modules

- `market`: market status, all-market status, master quote, F&O pre-open
- `options`: option-chain v3, contract info, currency option chain
- `historical`: foCPV, strike-specific derivatives, spot history, settlement statistics
- `analysis`: most-active underlying and OI spurts
- `snapshots`: ranked derivative snapshots
- `derivatives`: equity, currency, commodity, and interest-rate derivative feeds
- `reports`: daily/monthly/merged catalogues, `/api/reports`, `/api/zipem`, direct downloads
- `reference`: symbols, financial statistics, notifications, regulatory status, notes

## Important operational notes

NSE website endpoints are unofficial and may change. The SDK warms a browser-like session on the NSE homepage, reuses cookies, retries transient failures, and refreshes the session after 401/403 responses. Do not hard-code copied browser cookies.

For bulk historical options, avoid broad requests that hit the observed response cap. Use short date windows and, for options, explicit expiry, option type, and strike where possible.

## Milestone 1 foundation (v1.1.0)

Milestone 1 adds a central `SDKConfig`, structured logging, a thread-safe session manager,
exponential retry/backoff, request throttling, automatic session ageing/refresh, an optional
JSON disk cache, context-manager cleanup, a health check, and foundation tests.

Run:

```bash
python -m compileall -q nsedatasdk
pytest -q
python examples/milestone1_diagnostics.py
```

Environment variables are supported, including `NSESDK_TIMEOUT`, `NSESDK_RETRY_ATTEMPTS`,
`NSESDK_LOG_LEVEL`, `NSESDK_LOG_FILE`, `NSESDK_CACHE_ENABLED`, and `NSESDK_CACHE_DIR`.
