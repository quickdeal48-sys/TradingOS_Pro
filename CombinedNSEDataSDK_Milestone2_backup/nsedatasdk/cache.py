from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path
from typing import Any


class JSONDiskCache:
    """Small optional JSON cache for idempotent GET responses."""

    def __init__(self, directory: Path, ttl_seconds: int = 60) -> None:
        self.directory = directory
        self.ttl_seconds = ttl_seconds
        self.directory.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def make_key(endpoint: str, params: dict[str, Any] | None) -> str:
        payload = json.dumps({"endpoint": endpoint, "params": params or {}}, sort_keys=True, default=str)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _path(self, key: str) -> Path:
        return self.directory / f"{key}.json"

    def get(self, key: str) -> Any | None:
        path = self._path(key)
        if not path.exists():
            return None
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            if time.time() - float(payload["stored_at"]) > self.ttl_seconds:
                path.unlink(missing_ok=True)
                return None
            return payload["value"]
        except (OSError, ValueError, KeyError, TypeError):
            path.unlink(missing_ok=True)
            return None

    def set(self, key: str, value: Any) -> None:
        path = self._path(key)
        temp = path.with_suffix(".tmp")
        payload = {"stored_at": time.time(), "value": value}
        temp.write_text(json.dumps(payload, ensure_ascii=False, default=str), encoding="utf-8")
        temp.replace(path)

    def clear(self) -> int:
        count = 0
        for path in self.directory.glob("*.json"):
            path.unlink(missing_ok=True)
            count += 1
        return count
