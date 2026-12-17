import os
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from airflow.exceptions import AirflowFailException, AirflowSkipException
from dotenv import load_dotenv

from src.extract_data.errors import FlightDataNotFoundError
from src.extract_data.flight_data import LufthansaFly
from src.extract_data.weather_data import Weather
from src.lufthansa.errors import LufthansaAuthError


@contextmanager
def translate_to_airflow_exceptions() -> Iterator[None]:
    try:
        yield
    except LufthansaAuthError as error:
        raise AirflowFailException(str(error)) from error
    except FlightDataNotFoundError as error:
        raise AirflowSkipException(str(error)) from error


load_dotenv()
datas_path = os.getenv("EXTRACTED_PATH")

filename_flight = "_flightdatas.parquet"
filename_weather = "_weatherdatas.parquet"
filename_fids = "_FIDS.parquet"


class GetDatas:
    """
    Class Scheduler
    Outputs:
        - get_flights(self, time: str) : extract flight data for a given date and save it in a parquet file
        - get_weather(self) : extract weather data for a given date and save it in a parquet file
    """

    def __init__(self, date: str):
        """
        date = 'AAAA-MM-DD'
        """
        import polars as pl

        self.pl = pl
        self.date = date

    # Generate the files for flight  ================================================
    def get_flights(self, time: str):
        """
        time = 'HH:MM'
        """
        date_time = self.date + "T" + time

        with translate_to_airflow_exceptions():
            self.df_flight_list = LufthansaFly(date_time).extract_flights()

        if self.df_flight_list.is_empty():
            print("[INFO] No available datas")
            return

        name_data_file = self.date + filename_flight
        file_path = os.path.join(datas_path, name_data_file)

        if os.path.exists(file_path):
            df_existant = self.pl.read_parquet(file_path)
            df_final = self.pl.concat([df_existant, self.df_flight_list], how="vertical")
            df_final.write_parquet(file_path)
            print(f"[INFO] Datas are added in the: {file_path} file !")

        else:
            self.df_flight_list.write_parquet(file_path)
            print(f"[INFO] Datas are available in the: {file_path} file !")

    # Generate the file for weather  ================================================
    def get_weather(self, airport_references_path: Path):
        with translate_to_airflow_exceptions():
            self.df_weather = Weather(airport_references_path).extract_weather(self.date)
        self.save_weather()

    def save_weather(self):
        name_data_file = self.date + filename_weather
        file_path = os.path.join(datas_path, name_data_file)

        self.df_weather.write_parquet(file_path)
        print(f"[INFO] Datas are available in the: {file_path} file !")
