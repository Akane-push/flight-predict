import datetime

from fastapi import HTTPException, status

DATE_FORMAT = "%Y-%m-%d"
TIME_FORMAT = "%H:%M"


def _matches_format(value: str, expected_format: str) -> bool:
    try:
        parsed = datetime.datetime.strptime(value, expected_format)
    except ValueError:
        return False
    # strptime accepts "2026-1-5": the value must also be written exactly as expected,
    # because it is used as is in the name of the extracted files.
    return parsed.strftime(expected_format) == value


def validate_date_format(date_str: str) -> None:
    if not _matches_format(date_str, DATE_FORMAT):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"[ERROR] Invalid date format: '{date_str}'. Expected YYYY-MM-DD.",
        )


def validate_time_format(time_str: str) -> None:
    if not _matches_format(time_str, TIME_FORMAT):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"[ERROR] Invalid time format: '{time_str}'. Expected HH:mm.",
        )
