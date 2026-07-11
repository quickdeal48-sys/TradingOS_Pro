from __future__ import annotations

import os
import gzip
import hashlib
import json
from dataclasses import dataclass
from datetime import datetime, UTC
from pathlib import Path
from typing import Any

from .collector_config import CollectorConfig


@dataclass(slots=True)
class StorageResult:
    payload_path: Path
    metadata_path: Path
    sha256: str
    bytes_written: int


class StorageManager:
    """Handles local storage of collected NSE payloads."""

    def __init__(self, config: CollectorConfig):
        self.config = config

    def _timestamp(self) -> str:
        return datetime.now(UTC).strftime("%Y%m%dT%H%M%S_%fZ")

    def _safe_name(self, endpoint: str) -> str:
        return (
            endpoint.strip("/")
            .replace("/", "_")
            .replace("-", "_")
        )

    def _endpoint_directory(self, endpoint: str) -> Path:
        """
        Create:

        data/
            nse/
                raw/
                    endpoint/
                        YYYY/
                            MM/
                                DD/
        """

        now = datetime.now(UTC)

        name = self._safe_name(endpoint)

        directory = (
            self.config.root_dir
            / self.config.raw_dir
            / name
            / f"{now.year:04d}"
            / f"{now.month:02d}"
            / f"{now.day:02d}"
        )

        directory.mkdir(
            parents=True,
            exist_ok=True,
        )

        return directory

    def _atomic_write_bytes(
        self,
        target: Path,
        data: bytes,
    ) -> None:
        temp_path = target.with_name(
            f".{target.name}.tmp"
        )

        try:
            temp_path.write_bytes(data)
            os.replace(temp_path, target)
        finally:
            if temp_path.exists():
                temp_path.unlink()


    def save_payload(
        self,
        endpoint: str,
        payload: Any,
        metadata: dict[str, Any],
    ) -> StorageResult:

        directory = self._endpoint_directory(endpoint)

        timestamp = self._timestamp()

        if self.config.gzip:
            payload_path = directory / f"{timestamp}.json.gz"
        else:
            payload_path = directory / f"{timestamp}.json"

        metadata_path = (
            directory /
            f"{timestamp}{self.config.metadata_extension}"
        )

        payload_bytes = json.dumps(
            payload,
            indent=2,
            ensure_ascii=False,
        ).encode("utf-8")

        sha256 = hashlib.sha256(payload_bytes).hexdigest()

        if self.config.gzip:
            compressed_bytes = gzip.compress(payload_bytes)
            self._atomic_write_bytes(
                payload_path,
                compressed_bytes,
            )
        else:
            self._atomic_write_bytes(
                payload_path,
                payload_bytes,
            )

        metadata = dict(metadata)

        metadata["sha256"] = sha256
        metadata["bytes"] = len(payload_bytes)
        metadata["saved_at_utc"] = datetime.now(
            UTC
        ).isoformat()

        metadata_bytes = json.dumps(
            metadata,
            indent=2,
            ensure_ascii=False,
        ).encode("utf-8")

        self._atomic_write_bytes(
            metadata_path,
            metadata_bytes,
        )

        return StorageResult(
            payload_path=payload_path,
            metadata_path=metadata_path,
            sha256=sha256,
            bytes_written=len(payload_bytes),
        )

