from pathlib import Path

from nsedatasdk import NSEDataSDK, SDKConfig
from nsedatasdk.cache import JSONDiskCache


def test_config_defaults() -> None:
    config = SDKConfig()
    assert config.base_url.startswith("https://")
    assert config.retry_attempts >= 1


def test_cache_round_trip(tmp_path: Path) -> None:
    cache = JSONDiskCache(tmp_path, ttl_seconds=60)
    key = cache.make_key("/api/test", {"x": 1})
    cache.set(key, {"ok": True})
    assert cache.get(key) == {"ok": True}


def test_sdk_module_wiring() -> None:
    sdk = NSEDataSDK(config=SDKConfig(min_request_interval_seconds=0))
    assert sdk.market is not None
    assert sdk.options is not None
    assert sdk.reports is not None
    sdk.close()
