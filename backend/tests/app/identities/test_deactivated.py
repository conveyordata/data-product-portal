from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.identities.service import ensure_identity_not_deactivated
from app.users.model import User
from tests.factories import GroupFactory, UserFactory
from tests.session_util import row_lock_modes


def test_ensure_identity_not_deactivated__locks_the_user_row(session):
    user = UserFactory()

    ensure_identity_not_deactivated(user.id, session)

    assert "For Update" in row_lock_modes(session, User.__table__, user.id)


def test_ensure_identity_not_deactivated__refuses_deactivated_user(session):
    user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

    with pytest.raises(HTTPException) as exc_info:
        ensure_identity_not_deactivated(user.id, session)

    assert exc_info.value.status_code == 400


def test_ensure_identity_not_deactivated__allows_groups(session):
    ensure_identity_not_deactivated(GroupFactory().id, session)
