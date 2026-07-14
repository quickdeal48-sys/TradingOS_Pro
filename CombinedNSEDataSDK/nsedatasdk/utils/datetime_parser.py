"""
Common NSE date/time parsing utilities.
"""

from __future__ import annotations

from datetime import date, datetime
from typing import Any


NSE_DATETIME_FORMATS = (
    "%d-%b-%Y %H:%M:%S",
    "%d-%b-%Y %H:%M",
)

NSE_DATE_FORMATS = (
    "%d-%b-%Y",
)


def parse_nse_datetime(value: Any) -> datetime | None:
    """
    Parse NSE datetime values.
    """

    if value in ("", None):
        return None

    if isinstance(value, datetime):
        return value

    for fmt in NSE_DATETIME_FORMATS:
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass

    # Accept date-only values as midnight.

    for fmt in NSE_DATE_FORMATS:
        try:
            return datetime.strptime(str(value), fmt)
        except ValueError:
            pass


    try:
        return datetime.fromisoformat(
            str(value).replace("Z", "+00:00")
        )
    except Exception:
        return None


def parse_nse_date(value: Any) -> date | None:
    """
    Parse NSE date values.
    """

    if value in ("", None):
        return None

    if isinstance(value, date):
        return value

    for fmt in NSE_DATE_FORMATS:
        try:
            return datetime.strptime(str(value), fmt).date()
        except ValueError:
            pass

    try:
        return date.fromisoformat(str(value))
    except Exception:
        return None

