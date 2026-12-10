from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import insert, select

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.model import AdminElevation
from app.authorization.admin.schema_response import ElevationStatus
from app.users.model import User
from tests.admin_util import in_minutes
from tests.factories import AdminElevationFactory, UserFactory
from tests.session_util import row_lock_modes


class TestAdminElevations:
    def test_is_admin__forgets_its_answer_when_a_transaction_ends(self, session):
        user = UserFactory()
        elevations = AdminElevations(session)
        assert elevations.is_admin(user.id) is False

        with session.begin_nested():
            session.execute(insert(AdminElevation).values(id=uuid4(), user_id=user.id))

        assert elevations.is_admin(user.id) is True

    def test_current__prefers_a_permanent_elevation(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)
        AdminElevationFactory(user_id=user.id, expiry=None)

        assert AdminElevations(session).current(user.id).elevation == (
            ElevationStatus.PERMANENT
        )

    def test_start__revokes_the_previous_elevation(self, session):
        user = UserFactory()
        elevations = AdminElevations(session)
        elevations.start(user.id, in_minutes(10))

        elevations.start(user.id, in_minutes(20))

        revoked_at = session.scalars(
            select(AdminElevation.revoked_at).where(AdminElevation.user_id == user.id)
        ).all()
        assert sorted(value is None for value in revoked_at) == [False, True]

    def test_start__stores_expiry_in_utc(self, session):
        user = UserFactory()
        expiry = datetime.now(timezone(timedelta(hours=2))).replace(
            microsecond=0
        ) + timedelta(minutes=10)

        AdminElevations(session).start(user.id, expiry)

        assert session.scalar(
            select(AdminElevation.expiry).where(AdminElevation.user_id == user.id)
        ) == expiry.astimezone(timezone.utc).replace(tzinfo=None)

    def test_start__refuses_more_than_an_hour(self, session):
        user = UserFactory()

        with pytest.raises(HTTPException) as error:
            AdminElevations(session).start(user.id, in_minutes(61))

        assert error.value.status_code == 400
        assert AdminElevations(session).is_admin(user.id) is False

    def test_start__refuses_an_expiry_in_the_past(self, session):
        user = UserFactory()

        with pytest.raises(HTTPException) as error:
            AdminElevations(session).start(user.id, in_minutes(-1))

        assert error.value.status_code == 400

    def test_start__is_seen_after_an_earlier_check(self, session):
        user = UserFactory()
        elevations = AdminElevations(session)
        assert elevations.is_admin(user.id) is False

        elevations.start(user.id, in_minutes(10))

        assert elevations.is_admin(user.id) is True

    def test_revoke__ends_temporary_admin(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)
        elevations = AdminElevations(session)
        assert elevations.is_admin(user.id) is True

        elevations.revoke(user.id)

        assert elevations.is_admin(user.id) is False

    def test_revoke__locks_the_user_like_start(self, session):
        user = UserFactory()

        AdminElevations(session).revoke(user.id)

        assert "For Update" in row_lock_modes(session, User.__table__, user.id)

    def test_revoke__keeps_permanent_elevation(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id, expiry=None)

        AdminElevations(session).revoke(user.id)

        assert AdminElevations(session).is_admin(user.id) is True
