import json
from pathlib import Path

from nsedatasdk.intelligence import build_intelligence, write_intelligence


def _registry(tmp_path: Path) -> Path:
    p = tmp_path / "registry.json"
    p.write_text(json.dumps({"endpoints": [{
        "endpoint_id": "abc123", "host": "www.nseindia.com", "path": "/api/marketStatus",
        "methods": ["GET"], "category": "market", "calls": 10,
        "statuses": {"200": 10}, "content_types": {"application/json": 10},
        "parameters": [], "response_shapes": ["{marketState:list}"], "source_files": ["one.har"],
        "first_seen_index": 1, "notes": []
    }]}), encoding="utf-8")
    return p


def test_build_registry_only(tmp_path):
    report = build_intelligence(_registry(tmp_path))
    assert report.summary["endpoint_count"] == 1
    ep = report.endpoints[0]
    assert ep.success_rate == 1.0
    assert ep.cache_ttl_seconds == 5
    assert ep.stability_label in {"stable", "generally_stable"}


def test_har_header_and_parameter_profiling(tmp_path):
    har = tmp_path / "sample.har"
    har.write_text(json.dumps({"log": {"entries": [{
        "time": 123.4,
        "request": {
            "url": "https://www.nseindia.com/api/marketStatus?foo=1",
            "headers": [{"name": "Cookie", "value": "secret"}, {"name": "Referer", "value": "x"}],
        },
        "response": {"content": {"size": 512}}
    }]}}), encoding="utf-8")
    report = build_intelligence(_registry(tmp_path), [har])
    ep = report.endpoints[0]
    assert ep.cookies_observed is True
    assert ep.referer_observed is True
    assert ep.latency_ms_p50 == 123.4
    assert ep.response_bytes_median == 512
    assert ep.parameters[0].name == "foo"
    assert "cookie" not in ep.request_headers_observed


def test_write_outputs(tmp_path):
    report = build_intelligence(_registry(tmp_path))
    paths = write_intelligence(report, tmp_path / "out")
    assert Path(paths["json"]).exists()
    assert Path(paths["csv"]).exists()
    assert Path(paths["markdown"]).exists()
