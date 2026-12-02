class LufthansaApiError(Exception):
    """Unexpected response from the Lufthansa API (not retryable)."""


class LufthansaTransientError(LufthansaApiError):
    """Temporary failure (timeout, 429, 5xx): a retry may succeed."""


class LufthansaAuthError(LufthansaApiError):
    """Token rejected (401/403): retrying is pointless."""
