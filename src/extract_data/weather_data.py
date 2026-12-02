import os
from datetime import datetime, timedelta
from functools import cache, lru_cache
from typing import Literal

import openmeteo_requests
import polars as pl
import requests_cache
from dotenv import load_dotenv
from retry_requests import retry

from src.extract_data.errors import FlightDataNotFoundError

# Loading required files
filename_flight = "_flightdatas.parquet"


@lru_cache(maxsize=1)
def _airport_references() -> pl.DataFrame:
    folder = os.path.dirname(__file__)
    return pl.read_parquet(
        os.path.join(folder, "..", "reference_data", "airports_references.parquet")
    )


def _extracted_path() -> str:
    load_dotenv()
    path = os.getenv("EXTRACTED_PATH")
    if not path:
        raise ValueError("EXTRACTED_PATH is not set")
    return path


# Open-Meteo config  ================================================
FORECAST_CACHE_TTL_SECONDS = 3600  # Open-Meteo refreshes forecasts several times a day

# Past data never changes: cache forever. Forecasts do: short TTL.
CACHE_POLICIES = {
    "archive": (".cache_archive", -1),
    "forecast": (".cache_forecast", FORECAST_CACHE_TTL_SECONDS),
}


@cache
def _openmeteo_client(source: Literal["archive", "forecast"]) -> openmeteo_requests.Client:
    cache_name, expire_after = CACHE_POLICIES[source]
    cache_session = requests_cache.CachedSession(cache_name, expire_after=expire_after)
    return openmeteo_requests.Client(session=retry(cache_session, retries=5, backoff_factor=0.2))


class Weather:
    """
    Class to extract weather data
    Outputs:
        - extract_weather(date: str) : extract weather data for a given date
        - extract_scheduled_weather(df_flights: pl.DataFrame) : extract weather for all flights in a dataframe
    """

    # Outputs  ================================================
    def extract_weather(self, date: str):
        """
        date = 'AAAA-MM-DD'
        """
        self.date = date

        datas_date = datetime.strptime(self.date, "%Y-%m-%d").date()
        threshold_date = datetime.now().date() - timedelta(days=4)

        if datas_date <= threshold_date:
            self.url = "https://archive-api.open-meteo.com/v1/archive"
            self.client = _openmeteo_client("archive")
        else:
            self.url = "https://api.open-meteo.com/v1/forecast"
            self.client = _openmeteo_client("forecast")

        return self.openmeteo_extract()

    def extract_scheduled_weather(self, df_flights: pl.DataFrame):
        df_IATA = pl.concat([df_flights["Departure_IATA"], df_flights["Arrival_IATA"]])
        self.load_coordinates(df_IATA.unique().to_list())

        self.url = "https://api.open-meteo.com/v1/forecast"
        params = {
            "latitude": self.df_IATA_l_L["Latitude"].to_list(),
            "longitude": self.df_IATA_l_L["Longitude"].to_list(),
            "hourly": [
                "temperature_2m",
                "wind_speed_100m",
                "wind_direction_100m",
                "surface_pressure",
                "weather_code",
                "precipitation",
                "wind_gusts_10m",
                "wind_direction_10m",
                "wind_speed_10m",
                "cloud_cover",
                "cloud_cover_low",
                "cloud_cover_mid",
                "cloud_cover_high",
            ],
            "timezone": "auto",
            "forecast_days": 1,
            "past_days": 1,
        }
        self.responses = _openmeteo_client("forecast").weather_api(self.url, params=params)

        return self.openmeteo_separate()

    # Extract IATA list, longitude and latitude  ================================================
    def load_coordinates(self, iata_codes: list[str]) -> None:
        references = _airport_references().filter(pl.col("Airport_IATA").is_in(iata_codes))
        self.liste_IATA = references["Airport_IATA"].to_list()
        self.df_IATA_l_L = references.drop(references.columns[:3])

    def flight_airports(self) -> list[str]:
        file_path = os.path.join(_extracted_path(), self.date + filename_flight)

        if not os.path.exists(file_path):
            raise FlightDataNotFoundError(f"No {self.date + filename_flight} file existing")

        flights = pl.read_parquet(file_path)
        airports = pl.concat([flights["Departure_IATA"], flights["Arrival_IATA"]])

        return airports.unique().to_list()

    # Generate data for extract_weather() output  ================================================
    def openmeteo_extract(self):
        self.load_coordinates(self.flight_airports())

        params = {
            "latitude": self.df_IATA_l_L["Latitude"].to_list(),
            "longitude": self.df_IATA_l_L["Longitude"].to_list(),
            "start_date": (datetime.strptime(self.date, "%Y-%m-%d") - timedelta(days=1)).strftime(
                "%Y-%m-%d"
            ),
            "end_date": self.date,
            "hourly": [
                "temperature_2m",
                "wind_speed_100m",
                "wind_direction_100m",
                "surface_pressure",
                "weather_code",
                "precipitation",
                "wind_gusts_10m",
                "wind_direction_10m",
                "wind_speed_10m",
                "cloud_cover",
                "cloud_cover_low",
                "cloud_cover_mid",
                "cloud_cover_high",
            ],
            "timezone": "auto",
        }
        self.responses = self.client.weather_api(self.url, params=params)

        return self.openmeteo_separate()

    # Transform Open-Meteo data into a DataFrame  ================================================
    def openmeteo_separate(self):
        self.hourly_df = pl.DataFrame()
        for i in range(len(self.responses)):
            response = self.responses[i]
            hourly = response.Hourly()
            hourly_temperature_2m = hourly.Variables(0).ValuesAsNumpy()
            hourly_wind_speed_100m = hourly.Variables(1).ValuesAsNumpy()
            hourly_wind_direction_100m = hourly.Variables(2).ValuesAsNumpy()
            hourly_surface_pressure = hourly.Variables(3).ValuesAsNumpy()
            hourly_weather_code = hourly.Variables(4).ValuesAsNumpy()
            hourly_precipitation = hourly.Variables(5).ValuesAsNumpy()

            hourly_data = {
                "date": pl.datetime_range(
                    start=datetime.fromtimestamp(hourly.Time() + response.UtcOffsetSeconds()),
                    end=datetime.fromtimestamp(hourly.TimeEnd() + response.UtcOffsetSeconds()),
                    interval=f"{hourly.Interval()}s",
                    closed="left",
                    eager=True,
                )
            }

            hourly_data["IATA"] = self.liste_IATA[i]
            hourly_data["Temperature_2m"] = hourly_temperature_2m
            hourly_data["Wind_Speed_100m"] = hourly_wind_speed_100m
            hourly_data["Wind_Direction_100m"] = hourly_wind_direction_100m
            hourly_data["Surface_Pressure"] = hourly_surface_pressure
            hourly_data["Weather_Code"] = hourly_weather_code
            hourly_data["Precipitation"] = hourly_precipitation

            hourly_data = pl.DataFrame(data=hourly_data)
            dates_list = hourly_data["date"].dt.date().to_list()
            hours_list = hourly_data["date"].dt.strftime("%H:%M").to_list()
            hourly_data = hourly_data.drop("date")
            hourly_data.insert_column(1, pl.Series("Date", dates_list))
            hourly_data.insert_column(2, pl.Series("Time", hours_list))

            self.hourly_df = pl.concat([self.hourly_df, hourly_data])
        return self.hourly_df
