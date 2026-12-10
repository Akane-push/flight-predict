import pytest
import requests

from src.lufthansa import lufthansa_http
from src.lufthansa.errors import (
    LufthansaApiError,
    LufthansaAuthError,
    LufthansaTransientError,
)

URL = "https://example.com/flights"


class FakeResponse:
    def __init__(self, status_code: int, payload: dict | None = None):
        self.status_code = status_code
        self.url = URL
        self._payload = payload or {}

    def json(self) -> dict:
        return self._payload


def _patch_get(monkeypatch, response=None, error=None):
    def fake_get(*args, **kwargs):
        if error:
            raise error
        return response

    monkeypatch.setattr(lufthansa_http.requests, "get", fake_get)


@pytest.mark.parametrize(
    ("status_code", "expected_error"),
    [
        (401, LufthansaAuthError),
        (403, LufthansaAuthError),
        (404, LufthansaApiError),
        (429, LufthansaTransientError),
        (504, LufthansaTransientError),
    ],
)
def test_raises_the_error_matching_the_status(monkeypatch, status_code, expected_error):
    _patch_get(monkeypatch, FakeResponse(status_code))

    with pytest.raises(LufthansaApiError) as error:
        lufthansa_http.get_json(URL, {})

    # Exact type: the two other errors are subclasses of LufthansaApiError.
    assert error.type is expected_error


@pytest.mark.parametrize("network_error", [requests.Timeout(), requests.ConnectionError()])
def test_raises_transient_error_when_api_is_unreachable(monkeypatch, network_error):
    _patch_get(monkeypatch, error=network_error)

    with pytest.raises(LufthansaTransientError):
        lufthansa_http.get_json(URL, {})


def test_returns_payload_on_200(monkeypatch):
    _patch_get(monkeypatch, FakeResponse(200, {"ok": True}))

    assert lufthansa_http.get_json(URL, {}) == {"ok": True}
