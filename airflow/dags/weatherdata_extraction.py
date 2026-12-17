from datetime import timedelta

import pendulum
from airflow.sdk import dag, task
from airflow.timetables.interval import CronDataIntervalTimetable

from src.reference_data.airport_references_location import airport_references_path
from src.tools.get_datas import GetDatas


@dag(
    dag_id="run_weather_extraction",
    description="A simple Extract pipeline",
    schedule=CronDataIntervalTimetable("0 1 * * *", timezone="Europe/Paris"),
    start_date=pendulum.datetime(2026, 5, 9, tz=pendulum.timezone("Europe/Paris")),
    catchup=False,
    max_active_runs=1,
    default_args={
        "retries": 3,
        "retry_delay": timedelta(minutes=5),
        "retry_exponential_backoff": True,
        "max_retry_delay": timedelta(minutes=15),
    },
    tags=["prod", "elt", "extract"],
    doc_md="""
    Extract weather everyday
    """,
)
def extractor():

    @task(task_id="extract_weather_archive")
    def run_extraction(data_interval_start=None):
        target = data_interval_start.in_timezone("Europe/Paris").to_date_string()
        extractor = GetDatas(target).get_weather(airport_references_path())
        return extractor

    run_extraction()


extractor()
