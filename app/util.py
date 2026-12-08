from datetime import datetime, timezone


def utc_now():
    """ISO 8601 timestamp in UTC (the format used in every table)."""
    return datetime.now(timezone.utc).isoformat(timespec="seconds")