from functools import lru_cache
from zoneinfo import available_timezones


@lru_cache(maxsize=1)
def _known_timezones() -> frozenset[str]:
    return frozenset(available_timezones())


def validate_timezone(value: str) -> str:
    """Return `value` if it is an IANA timezone identifier (e.g. "Asia/Kolkata")."""
    if value not in _known_timezones():
        raise ValueError(f"'{value}' is not a valid IANA timezone")
    return value
