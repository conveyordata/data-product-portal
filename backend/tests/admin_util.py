from datetime import UTC, datetime, timedelta

from app.users.schema import User
from tests.factories import UserFactory


def eligible_user(**kwargs) -> User:
    return UserFactory(can_become_admin=True, **kwargs)


def in_minutes(minutes: int) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=minutes)
