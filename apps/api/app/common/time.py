from datetime import UTC, datetime


def utcnow() -> datetime:
    """Current time as an aware UTC datetime. The single clock used by services."""
    return datetime.now(UTC)
