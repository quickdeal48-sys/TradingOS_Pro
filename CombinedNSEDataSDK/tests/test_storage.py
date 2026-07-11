from pathlib import Path

from nsedatasdk.collector_config import CollectorConfig
from nsedatasdk.storage import StorageManager


def test_storage_manager(tmp_path: Path):

    config = CollectorConfig(
        root_dir=tmp_path,
        gzip=True,
    )

    storage = StorageManager(config)

    result = storage.save_payload(
        endpoint="/api/marketStatus",
        payload={
            "marketState": "Open"
        },
        metadata={
            "status": 200
        },
    )

    assert result.payload_path.exists()
    assert result.metadata_path.exists()

    assert result.bytes_written > 0

    assert len(result.sha256) == 64

