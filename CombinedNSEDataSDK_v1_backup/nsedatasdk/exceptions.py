class NSESDKError(RuntimeError):
    """Base SDK exception."""


class NSEHTTPError(NSESDKError):
    def __init__(self, status_code: int, url: str, body: str = "") -> None:
        super().__init__(f"NSE HTTP {status_code}: {url}\n{body[:500]}")
        self.status_code = status_code
        self.url = url
        self.body = body


class NSEResponseError(NSESDKError):
    """Raised when an NSE response cannot be decoded as expected."""
