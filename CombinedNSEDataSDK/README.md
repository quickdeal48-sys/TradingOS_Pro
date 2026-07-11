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

## Milestone 2: Endpoint Discovery Engine (v1.2.0)

The discovery engine scans `.har` files, ZIP archives containing HARs, or whole directories.
It deduplicates NSE endpoints and infers:

- HTTP methods, status codes, and content types
- query/body parameter names, sample values, likely data types, and observed requiredness
- JSON top-level keys and compact response shapes
- endpoint categories and source capture files
- newly added, removed, or changed endpoints compared with an older registry

Run it from the TradingOS project root:

```bash
python CombinedNSEDataSDK/tools/discover_endpoints.py \
  "/mnt/e/HAR 107 7AM last ++/www.nseindia.com.har" \
  "/mnt/e/HAR Last" \
  "/mnt/e/www.nseindia.com.har" \
  --output endpoint_discovery
```

For ZIP captures:

```bash
python CombinedNSEDataSDK/tools/discover_endpoints.py \
  capture1.zip capture2.zip capture3.zip \
  --output endpoint_discovery
```

Outputs:

- `endpoint_registry.json` — full machine-readable registry
- `endpoint_registry.csv` — spreadsheet-friendly inventory
- `ENDPOINT_DISCOVERY.md` — readable summary

To compare a new capture with an earlier registry:

```bash
python CombinedNSEDataSDK/tools/discover_endpoints.py new_capture.har \
  --output endpoint_discovery_new \
  --diff endpoint_discovery/endpoint_registry.json
```

## Milestone 3.2 — Response Model Generator

The SDK can extract JSON response samples from HAR/ZIP captures, merge multiple samples per endpoint, infer nullability and optional fields, and generate Pydantic v2 models and versioned schema files.

```bash
python tools/capture_har_responses.py capture1.zip capture2.zip --output response_samples
python tools/generate_models.py response_samples --output nsedatasdk/generated_models --schemas schemas
```

Schema comparison:

```bash
python tools/generate_models.py response_samples_new \
  --output nsedatasdk/generated_models \
  --schemas schemas_new \
  --diff-against schemas
```


## Version 1.5 — Endpoint Intelligence Engine

Build an operational profile for every discovered endpoint:

```bash
python tools/build_endpoint_intelligence.py \
  docs/discovery_3_hars/endpoint_registry.json \
  /path/to/capture.har /path/to/capture.zip \
  --output endpoint_intelligence
```

The engine records stability, success rate, schema variants, observed header names, cookie/referer requirements, latency percentiles, response size, parameter likelihood, cache cadence, and retry/session policies. Sensitive header values are never persisted.
