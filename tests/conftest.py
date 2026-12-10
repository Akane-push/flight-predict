import importlib.util
from pathlib import Path
from types import ModuleType

import pytest
from fastapi.testclient import TestClient

from src.api_tools.api_rate_limiter import limiter

ROOT = Path(__file__).resolve().parents[1]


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
def predict_main() -> ModuleType:
    return load_main("api-predict")


@pytest.fixture
def predict_client(predict_main, monkeypatch) -> TestClient:
    monkeypatch.setenv("API_KEY", "test-key")
    return TestClient(predict_main.app)
