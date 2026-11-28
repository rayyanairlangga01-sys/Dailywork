from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from app.config import settings


def local_today():
    """Return the current calendar date in the application's configured timezone."""
    try:
        timezone = ZoneInfo(settings.timezone)
    except ZoneInfoNotFoundError as exc:
        raise ValueError(f"Invalid TIMEZONE setting: {settings.timezone}") from exc
    return datetime.now(timezone).date()
