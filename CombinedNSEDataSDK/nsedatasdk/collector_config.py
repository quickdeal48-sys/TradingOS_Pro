from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass(slots=True)
class CollectorConfig:
    """Configuration for NSE endpoint collection and local storage."""

    root_dir: Path = Path("data/nse")
    gzip: bool = True
    validate: bool = True
    save_metadata: bool = True
    save_raw: bool = True

    raw_dir: str = "raw"
    drift_dir: str = "drift"
    metadata_extension: str = ".meta.json"

