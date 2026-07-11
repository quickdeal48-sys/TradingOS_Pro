from pathlib import Path

from nsedatasdk.client import HTTPClient
from nsedatasdk.collector import IntelligenceDrivenCollector
from nsedatasdk.config import SDKConfig
from nsedatasdk.session import NSESession


def test_live_market_status(tmp_path: Path):

    config = SDKConfig()

    session = NSESession(config=config)

    http = HTTPClient(
        session=session,
        config=config,
    )

    collector = IntelligenceDrivenCollector(
        http=http,
    )

    collector.storage.config.root_dir = tmp_path

    result = collector.collect_endpoint(
        "/api/marketStatus"
    )

    session.close()

    assert result.success

    assert result.payload_path is not None

    assert result.payload_path.exists()

    assert result.metadata_path is not None

    assert result.metadata_path.exists()

