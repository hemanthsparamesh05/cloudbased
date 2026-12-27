from datetime import datetime, timezone


def utc_iso(value: datetime | None) -> str:
    """SQLite stores times in UTC without saying so; add it so browsers convert correctly."""
    if value is None:
        return ""
    return (value if value.tzinfo else value.replace(tzinfo=timezone.utc)).isoformat()
