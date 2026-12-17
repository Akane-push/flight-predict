import importlib.util
import json
from pathlib import Path
from types import ModuleType

import httpx
import polars as pl
import pytest
from fastapi.testclient import TestClient

from src.api_tools.api_rate_limiter import limiter
from src.reference_data.airport_references_location import AIRPORT_REFERENCES_FILE

ROOT = Path(__file__).resolve().parents[1]

AIRPORT_REFERENCES = pl.DataFrame(
    {
        "Airport_Name": ["Charles de Gaulle", "Frankfurt", "Anaa"],
        "Country_Code": ["FR", "DE", "PF"],
        "Country_Name": ["France", "Germany", "French Polynesia"],
        "Latitude": [49.0128, 50.0333, -17.3525],
        "Longitude": [2.55, 8.5706, -145.51],
        "Airport_IATA": ["CDG", "FRA", "AAA"],  # AAA is not a studied airport
    }
)


@pytest.fixture(scope="session", autouse=True)
def reference_path(tmp_path_factory):
    """The real references are outside the repository: use a small synthetic copy."""
    folder = tmp_path_factory.mktemp("reference")
    AIRPORT_REFERENCES.write_parquet(folder / AIRPORT_REFERENCES_FILE)
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("REFERENCE_PATH", str(folder))
        yield folder


def load_main(service: str) -> ModuleType:
    """Both APIs have a main.py, and "api-predict" cannot be imported because of its hyphen."""
    module_name = f"{service.replace('-', '_')}_main"
    spec = importlib.util.spec_from_file_location(module_name, ROOT / service / "main.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.fixture(autouse=True)
def reset_rate_limits():
    """The limiter counts requests in memory: start every test from zero."""
    limiter.reset()


@pytest.fixture(scope="session")
def predict_main(reference_path) -> ModuleType:
    return load_main("api-predict")


@pytest.fixture
def predict_client(predict_main, monkeypatch) -> TestClient:
    monkeypatch.setenv("API_KEY", "test-key")
    return TestClient(predict_main.app)


class FakeAirflow:
    """Answers like the Airflow API and records the DAG runs it receives."""

    def __init__(self):
        self.auth_status = 200
        self.trigger_status = 200
        self.error = None
        self.dag_runs = []

    def handle(self, request: httpx.Request) -> httpx.Response:
        if self.error:
            raise self.error
        if request.method == "GET":
            return httpx.Response(self.auth_status, json={})
        self.dag_runs.append((request.url.path, json.loads(request.content)["conf"]))
        return httpx.Response(self.trigger_status, json={"state": "queued"})


@pytest.fixture
def fake_airflow() -> FakeAirflow:
    return FakeAirflow()


@pytest.fixture(scope="session")
def prod_main() -> ModuleType:
    return load_main("api-prod")


@pytest.fixture
def prod_client(prod_main, fake_airflow, monkeypatch) -> TestClient:
    transport = httpx.MockTransport(fake_airflow.handle)
    http_client = httpx.AsyncClient(transport=transport, base_url="http://airflow.test")
    monkeypatch.setattr(prod_main, "http_client", http_client)
    return TestClient(prod_main.app)
