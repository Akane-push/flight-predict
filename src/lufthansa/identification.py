import os

import requests
from dotenv import load_dotenv

from src.lufthansa.errors import (
    LufthansaApiError,
    LufthansaAuthError,
    LufthansaTransientError,
)
from src.lufthansa.lufthansa_http import REQUEST_TIMEOUT_SECONDS, raise_for_status

load_dotenv()


class LufthansaAPI:
    def __init__(self):
        self.client_id = os.getenv("Lufth_client_id")
        self.client_secret = os.getenv("Lufth_client_secret")
        self.url = "https://api.lufthansa.com/v1"
        self.token = None
        self.token = self.get_token()

    def get_token(self) -> str:
        if not self.client_id or not self.client_secret:
            raise LufthansaAuthError("Lufthansa credentials are not configured")

        try:
            response = requests.post(
                f"{self.url}/oauth/token",
                data={
                    "client_id": self.client_id,
                    "client_secret": self.client_secret,
                    "grant_type": "client_credentials",
                },
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except (requests.Timeout, requests.ConnectionError) as error:
            raise LufthansaTransientError("Lufthansa token endpoint unreachable") from error

        raise_for_status(response, auth_statuses=(400, 401, 403))

        try:
            self.token = response.json()["access_token"]
        except (ValueError, KeyError) as error:
            raise LufthansaApiError("Token response has no access_token") from error

        print("[INFO] Successfully authenticated with Lufthansa API.")
        return self.token
