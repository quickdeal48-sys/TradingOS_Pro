from __future__ import annotations


class NSESDKError(RuntimeError):
    """Base exception for NSEDataSDK."""


class NSEConfigurationError(NSESDKError):
    """Raised for invalid SDK configuration."""


class NSEConnectionError(NSESDKError):
    """Raised when the NSE endpoint cannot be reached after all retries."""


class NSEHTTPError(NSESDKError):
    def __init__(self, status_code: int, url: str, body: str = "") -> None:
        preview = body[:500].replace("\n", " ")
        super().__init__(f"NSE HTTP {status_code}: {url}\n{preview}")
        self.status_code = status_code
        self.url = url
        self.body = body


class NSEResponseError(NSESDKError):
    """Raised when an NSE response cannot be decoded or validated."""
