"""Time helpers shared across the agent layer."""
from datetime import datetime, timezone


def utc_now() -> datetime:
    """Current UTC time as a naive datetime.

    Drop-in replacement for datetime.utcnow(), which is deprecated since
    Python 3.12. The value stays naive so it matches the timestamps already
    stored in the database and in AgentMemory.
    """
    return datetime.now(timezone.utc).replace(tzinfo=None)
