# Endpoint Discovery Engine

The engine is intentionally offline: it reads saved HAR data and never sends captured cookies or headers back to NSE.
Sensitive headers are ignored. Sample URLs redact obvious token fields.

## Python API

```python
from nsedatasdk.discovery import EndpointDiscoveryEngine

engine = EndpointDiscoveryEngine()
summary = engine.scan(["capture.har", "more_captures.zip"])
engine.write_outputs(summary, "endpoint_discovery")
```

Set `include_archive_urls=True` to inventory direct `nsearchives.nseindia.com` files in addition to `/api/*` endpoints.
