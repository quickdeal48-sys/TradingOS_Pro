import json
import zipfile
from pathlib import Path

from nsedatasdk.discovery import EndpointDiscoveryEngine


def make_har(path: Path) -> None:
    payload = {
        "log": {
            "entries": [
                {
                    "request": {
                        "method": "GET",
                        "url": "https://www.nseindia.com/api/option-chain-v3?type=Indices&symbol=NIFTY",
                        "headers": [],
                    },
                    "response": {
                        "status": 200,
                        "headers": [{"name": "content-type", "value": "application/json"}],
                        "content": {"text": json.dumps({"records": {"data": []}, "filtered": {}})},
                    },
                },
                {
                    "request": {
                        "method": "GET",
                        "url": "https://www.nseindia.com/api/marketStatus",
                        "headers": [],
                    },
                    "response": {
                        "status": 200,
                        "headers": [{"name": "content-type", "value": "application/json"}],
                        "content": {"text": json.dumps({"marketState": []})},
                    },
                },
            ]
        }
    }
    path.write_text(json.dumps(payload), encoding="utf-8")


def test_scan_har_and_write(tmp_path):
    har = tmp_path / "sample.har"
    make_har(har)
    engine = EndpointDiscoveryEngine()
    summary = engine.scan([har])
    assert summary.har_files_scanned == 1
    assert summary.api_requests == 2
    assert {endpoint.path for endpoint in summary.endpoints} == {
        "/api/marketStatus", "/api/option-chain-v3"
    }
    option = next(endpoint for endpoint in summary.endpoints if endpoint.path.endswith("option-chain-v3"))
    assert [param.name for param in option.parameters] == ["symbol", "type"]
    assert "records" in option.response_top_level_keys
    outputs = engine.write_outputs(summary, tmp_path / "out")
    assert all(path.exists() for path in outputs.values())


def test_scan_zip(tmp_path):
    har = tmp_path / "sample.har"
    make_har(har)
    archive = tmp_path / "captures.zip"
    with zipfile.ZipFile(archive, "w") as zf:
        zf.write(har, "nested/sample.har")
    summary = EndpointDiscoveryEngine().scan([archive])
    assert summary.har_files_scanned == 1
    assert len(summary.endpoints) == 2


def test_diff(tmp_path):
    har = tmp_path / "sample.har"
    make_har(har)
    engine = EndpointDiscoveryEngine()
    summary = engine.scan([har])
    diff = engine.diff({"endpoints": []}, summary)
    assert len(diff["added"]) == 2
