from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


DEFAULT_USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
    "AppleWebKit/537.36 (KHTML, like Gecko) "
    "Chrome/150.0.0.0 Safari/537.36"
)


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(slots=True)
class SDKConfig:
    """Central configuration for all NSEDataSDK network operations."""

    base_url: str = "https://www.nseindia.com"
    homepage_path: str = "/"
    timeout_seconds: float = 30.0
    connect_timeout_seconds: float = 10.0
    retry_attempts: int = 3
    retry_backoff_seconds: float = 1.5
    min_request_interval_seconds: float = 0.25
    session_max_age_seconds: float = 900.0
    user_agent: str = DEFAULT_USER_AGENT
    log_level: str = "INFO"
    log_file: Path | None = None
    cache_enabled: bool = False
    cache_dir: Path = field(default_factory=lambda: Path(".cache/nsedatasdk"))
    cache_ttl_seconds: int = 60
    verify_tls: bool = True

    @classmethod
    def from_env(cls) -> "SDKConfig":
        """Build configuration from NSESDK_* environment variables."""
        log_file = os.getenv("NSESDK_LOG_FILE")
        return cls(
            base_url=os.getenv("NSESDK_BASE_URL", "https://www.nseindia.com").rstrip("/"),
            timeout_seconds=float(os.getenv("NSESDK_TIMEOUT", "30")),
            connect_timeout_seconds=float(os.getenv("NSESDK_CONNECT_TIMEOUT", "10")),
            retry_attempts=int(os.getenv("NSESDK_RETRY_ATTEMPTS", "3")),
            retry_backoff_seconds=float(os.getenv("NSESDK_RETRY_BACKOFF", "1.5")),
            min_request_interval_seconds=float(os.getenv("NSESDK_MIN_INTERVAL", "0.25")),
            session_max_age_seconds=float(os.getenv("NSESDK_SESSION_MAX_AGE", "900")),
            user_agent=os.getenv("NSESDK_USER_AGENT", DEFAULT_USER_AGENT),
            log_level=os.getenv("NSESDK_LOG_LEVEL", "INFO"),
            log_file=Path(log_file) if log_file else None,
            cache_enabled=_env_bool("NSESDK_CACHE_ENABLED", False),
            cache_dir=Path(os.getenv("NSESDK_CACHE_DIR", ".cache/nsedatasdk")),
            cache_ttl_seconds=int(os.getenv("NSESDK_CACHE_TTL", "60")),
            verify_tls=_env_bool("NSESDK_VERIFY_TLS", True),
        )
