from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.users.model import User, ensure_user_active
from tests.factories import GroupFactory, UserFactory
from tests.session_util import row_lock_modes


def test_ensure_user_active__locks_the_user_row(session):
    user = UserFactory()

    ensure_user_active(user.id, session)

    assert "For Update" in row_lock_modes(session, User.__table__, user.id)


def test_ensure_user_active__refuses_deactivated_user(session):
    user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

    with pytest.raises(HTTPException) as exc_info:
        ensure_user_active(user.id, session)

    assert exc_info.value.status_code == 400


def test_ensure_user_active__allows_groups(session):
    ensure_user_active(GroupFactory().id, session)
