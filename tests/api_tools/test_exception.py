import pytest
from fastapi import HTTPException

from src.api_tools.exception import validate_date_format, validate_time_format


def test_accepts_valid_date():
    validate_date_format("2026-12-10")


def test_rejects_french_date_format():
    with pytest.raises(HTTPException) as error:
        validate_date_format("10/12/2026")

    assert error.value.status_code == 400
    assert "YYYY-MM-DD" in error.value.detail


@pytest.mark.parametrize("invalid_date", ["", "hello", "2026-13-01", "2026-02-30", "2026-1-5"])
def test_rejects_invalid_date(invalid_date):
    with pytest.raises(HTTPException) as error:
        validate_date_format(invalid_date)

    assert error.value.status_code == 400


@pytest.mark.parametrize("valid_time", ["00:00", "09:30", "23:59"])
def test_accepts_valid_time(valid_time):
    validate_time_format(valid_time)


@pytest.mark.parametrize("invalid_time", ["", "24:00", "12:60", "9h30", "12:30:00", "9:5"])
def test_rejects_invalid_time(invalid_time):
    with pytest.raises(HTTPException) as error:
        validate_time_format(invalid_time)

    assert error.value.status_code == 400
