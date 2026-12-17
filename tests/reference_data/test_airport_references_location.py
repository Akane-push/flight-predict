from pathlib import Path

import pytest

from src.reference_data import airport_references_location


@pytest.fixture(autouse=True)
def ignore_dotenv(monkeypatch):
    """A local .env must not change the result."""
    monkeypatch.setattr(airport_references_location, "load_dotenv", lambda: None)


def test_points_to_the_file_in_the_reference_folder(monkeypatch):
    monkeypatch.setenv("REFERENCE_PATH", "/data/Reference Datas")

    path = airport_references_location.airport_references_path()

    assert path == Path("/data/Reference Datas/airports_references.parquet")


@pytest.mark.parametrize("value", [None, ""])
def test_fails_when_the_reference_folder_is_not_set(monkeypatch, value):
    if value is None:
        monkeypatch.delenv("REFERENCE_PATH", raising=False)
    else:
        monkeypatch.setenv("REFERENCE_PATH", value)

    with pytest.raises(ValueError, match="REFERENCE_PATH"):
        airport_references_location.airport_references_path()
