from pathlib import Path

from nsedatasdk import NSEDataSDK, SDKConfig


config = SDKConfig(
    log_level="INFO",
    log_file=Path("logs/nsedatasdk.log"),
    min_request_interval_seconds=0.25,
    cache_enabled=False,
)

with NSEDataSDK(config=config) as sdk:
    print("Health:", sdk.health_check())
    print("Market status type:", type(sdk.market.status()).__name__)
    print("Session warm:", sdk.session.is_warm)
