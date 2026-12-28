"""services/clock.py – The calendar of the people who use Varanbook."""

from datetime import UTC, datetime, timedelta, timezone

INDIA = timezone(timedelta(hours=5, minutes=30))


def month_of(now: datetime) -> tuple[datetime, datetime]:
    """The start of this month and of the next, by the clock in India."""
    start = now.astimezone(INDIA).replace(
        day=1, hour=0, minute=0, second=0, microsecond=0
    )
    return start, (start + timedelta(days=32)).replace(day=1)


def as_utc(value: datetime) -> datetime:
    """Some databases leave out the time zone, which is always UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)
