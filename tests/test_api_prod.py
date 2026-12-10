import httpx
import pytest

FLIGHT_URL = "/trigger-ad_hoc-flight/2026-12-10/09:30"
WEATHER_URL = "/trigger-ad_hoc-weather/2026-12-10"
TOKEN = {"Authorization": "Bearer test-token"}


def test_triggers_flight_dag_with_date_and_time(prod_client, fake_airflow):
    response = prod_client.post(FLIGHT_URL, headers=TOKEN)

    assert response.status_code == 201
    assert fake_airflow.dag_runs == [
        ("/api/v2/dags/ad_hoc_flight/dagRuns", {"date_val": "2026-12-10", "time_val": "09:30"})
    ]


def test_triggers_weather_dag_with_date(prod_client, fake_airflow):
    response = prod_client.post(WEATHER_URL, headers=TOKEN)

    assert response.status_code == 201
    assert fake_airflow.dag_runs == [
        ("/api/v2/dags/ad_hoc_weather/dagRuns", {"date_val": "2026-12-10"})
    ]


def test_rejects_missing_token(prod_client, fake_airflow):
    response = prod_client.post(FLIGHT_URL)

    assert response.status_code == 401
    assert fake_airflow.dag_runs == []


@pytest.mark.parametrize(("airflow_status", "expected_status"), [(401, 401), (500, 502)])
def test_does_not_trigger_when_airflow_refuses_the_token(
    prod_client, fake_airflow, airflow_status, expected_status
):
    fake_airflow.auth_status = airflow_status

    response = prod_client.post(FLIGHT_URL, headers=TOKEN)

    assert response.status_code == expected_status
    assert fake_airflow.dag_runs == []


@pytest.mark.parametrize("error", [httpx.ConnectError("down"), httpx.ReadTimeout("too slow")])
def test_returns_503_when_airflow_is_unreachable(prod_client, fake_airflow, error):
    fake_airflow.error = error

    response = prod_client.post(FLIGHT_URL, headers=TOKEN)

    assert response.status_code == 503


def test_does_not_trigger_with_invalid_date(prod_client, fake_airflow):
    response = prod_client.post("/trigger-ad_hoc-weather/2026-1-5", headers=TOKEN)

    assert response.status_code == 400
    assert fake_airflow.dag_runs == []


def test_returns_airflow_error_when_dag_does_not_exist(prod_client, fake_airflow):
    fake_airflow.trigger_status = 404

    response = prod_client.post(FLIGHT_URL, headers=TOKEN)

    assert response.status_code == 404
