import requests

from src.lufthansa.errors import (
    LufthansaApiError,
    LufthansaAuthError,
    LufthansaTransientError,
)

REQUEST_TIMEOUT_SECONDS = (5, 30)


def get_json(url: str, headers: dict[str, str]) -> dict:
    try:
        response = requests.get(url, headers=headers, timeout=REQUEST_TIMEOUT_SECONDS)
    except (requests.Timeout, requests.ConnectionError) as error:
        raise LufthansaTransientError(f"Lufthansa API unreachable: {url}") from error

    raise_for_status(response)

    try:
        return response.json()
    except ValueError as error:
        raise LufthansaApiError(f"Invalid JSON from {url}") from error


def raise_for_status(
    response: requests.Response,
    auth_statuses: tuple[int, ...] = (401, 403),
) -> None:
    status = response.status_code
    if status < 400:
        return
    message = f"Lufthansa API returned HTTP {status} for {response.url}"
    if status in auth_statuses:
        raise LufthansaAuthError(message)
    if status == 429 or status >= 500:
        raise LufthansaTransientError(message)
    raise LufthansaApiError(message)
