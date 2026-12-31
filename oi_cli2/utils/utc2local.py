from datetime import UTC, datetime, timedelta


def moscow_to_utc(dt: datetime) -> datetime:
  return dt - timedelta(hours=3)


def utc_to_local(utc_datetime: datetime) -> datetime:
  return utc_datetime.replace(tzinfo=UTC).astimezone().replace(tzinfo=None)
