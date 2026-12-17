from datetime import datetime

import polars as pl
import pytest

from src.extract_data import weather_data
from src.extract_data.errors import FlightDataNotFoundError
from src.reference_data.airport_references_location import AIRPORT_REFERENCES_FILE

ARCHIVE_URL = "https://archive-api.open-meteo.com/v1/archive"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"


class FrozenDatetime(datetime):
    """Today is always 2026-12-10, so the tests give the same result every day."""

    @classmethod
    def now(cls, tz=None):
        return cls(2026, 12, 10, 12, 0)


class FakeOpenMeteo:
    """Records the requests instead of calling Open-Meteo."""

    def __init__(self):
        self.source = None
        self.url = None
        self.params = None

    def client(self, source):
        self.source = source
        return self

    def weather_api(self, url, params):
        self.url = url
        self.params = params
        return []


@pytest.fixture
def open_meteo(monkeypatch, tmp_path) -> FakeOpenMeteo:
    fake = FakeOpenMeteo()
    monkeypatch.setattr(weather_data, "datetime", FrozenDatetime)
    monkeypatch.setattr(weather_data, "_openmeteo_client", fake.client)
    monkeypatch.setenv("EXTRACTED_PATH", str(tmp_path))
    return fake


@pytest.fixture
def references_file(reference_path):
    return reference_path / AIRPORT_REFERENCES_FILE


def save_flights(folder, date):
    flights = pl.DataFrame({"Departure_IATA": ["CDG"], "Arrival_IATA": ["FRA"]})
    flights.write_parquet(folder / f"{date}_flightdatas.parquet")


@pytest.mark.parametrize(
    ("date", "expected_source", "expected_url"),
    [
        ("2026-11-10", "archive", ARCHIVE_URL),  # one month ago
        ("2026-12-06", "archive", ARCHIVE_URL),  # 4 days ago: last archived day
        ("2026-12-07", "forecast", FORECAST_URL),  # 3 days ago: not archived yet
        ("2026-12-10", "forecast", FORECAST_URL),  # today
        ("2026-12-12", "forecast", FORECAST_URL),  # future
    ],
)
def test_uses_the_api_matching_the_date(
    open_meteo, references_file, tmp_path, date, expected_source, expected_url
):
    save_flights(tmp_path, date)

    weather_data.Weather(references_file).extract_weather(date)

    assert open_meteo.source == expected_source
    assert open_meteo.url == expected_url


def test_requests_the_flight_day_and_the_day_before(open_meteo, references_file, tmp_path):
    save_flights(tmp_path, "2026-12-01")

    weather_data.Weather(references_file).extract_weather("2026-12-01")

    assert open_meteo.params["start_date"] == "2026-11-30"
    assert open_meteo.params["end_date"] == "2026-12-01"


def test_requests_the_coordinates_of_the_flight_airports(open_meteo, references_file, tmp_path):
    save_flights(tmp_path, "2026-12-01")

    weather_data.Weather(references_file).extract_weather("2026-12-01")

    assert open_meteo.params["latitude"] == [49.0128, 50.0333]  # CDG, FRA
    assert open_meteo.params["longitude"] == [2.55, 8.5706]


def test_fails_without_calling_the_api_when_no_flight_was_extracted(open_meteo, references_file):
    with pytest.raises(FlightDataNotFoundError):
        weather_data.Weather(references_file).extract_weather("2026-12-01")

    assert open_meteo.url is None
