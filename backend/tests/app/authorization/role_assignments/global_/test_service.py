from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import insert, select

from app.authorization.role_assignments.global_.admin import is_admin
from app.authorization.role_assignments.global_.model import AdminElevation
from app.authorization.role_assignments.global_.service import RoleAssignmentService
from tests.factories import AdminElevationFactory, UserFactory


class TestRoleAssignmentService:
    def test_become_admin__stores_expiry_in_utc(self, session):
        user = UserFactory(can_become_admin=True)
        expiry = datetime.now(timezone(timedelta(hours=2))).replace(
            microsecond=0
        ) + timedelta(minutes=10)

        RoleAssignmentService(session).become_admin(user, expiry)

        assert session.scalar(
            select(AdminElevation.until).where(AdminElevation.user_id == user.id)
        ) == expiry.astimezone(timezone.utc).replace(tzinfo=None)

    def test_become_admin__ends_the_previous_elevation(self, session):
        user = UserFactory(can_become_admin=True)
        service = RoleAssignmentService(session)
        service.become_admin(user, datetime.now(timezone.utc) + timedelta(minutes=10))

        service.become_admin(user, datetime.now(timezone.utc) + timedelta(minutes=20))

        revoked = session.scalars(
            select(AdminElevation.revoked_at).where(AdminElevation.user_id == user.id)
        ).all()
        assert sorted(revoked is None for revoked in revoked) == [False, True]

    def test_revoke_admin__ends_temporary_admin(self, session):
        user = UserFactory(can_become_admin=True)
        service = RoleAssignmentService(session)
        service.become_admin(user, datetime.now(timezone.utc) + timedelta(minutes=10))

        service.revoke_admin(user)

        assert is_admin(session, user.id) is False

    def test_is_admin__sees_an_elevation_made_after_an_earlier_check(self, session):
        user = UserFactory()
        assert is_admin(session, user.id) is False

        AdminElevationFactory(user_id=user.id)

        assert is_admin(session, user.id) is True

    def test_is_admin__sees_a_revocation_after_an_earlier_check(self, session):
        user = UserFactory(can_become_admin=True)
        service = RoleAssignmentService(session)
        service.become_admin(user, datetime.now(timezone.utc) + timedelta(minutes=10))
        assert is_admin(session, user.id) is True

        service.revoke_admin(user)

        assert is_admin(session, user.id) is False

    def test_is_admin__forgets_its_answer_when_a_transaction_ends(self, session):
        user = UserFactory()
        assert is_admin(session, user.id) is False

        with session.begin_nested():
            session.execute(insert(AdminElevation).values(id=uuid4(), user_id=user.id))

        assert is_admin(session, user.id) is True

    def test_revoke_admin__keeps_permanent_elevation(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id, until=None)

        RoleAssignmentService(session).revoke_admin(user)

        assert is_admin(session, user.id) is True
