from datetime import datetime, timedelta, timezone
from uuid import uuid4

from sqlalchemy import column, func, insert, select, table

from app.authorization.role_assignments.global_.admin import AdminElevationService
from app.authorization.role_assignments.global_.model import AdminElevation
from tests.factories import AdminElevationFactory, UserFactory


def _in_minutes(minutes: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


class TestAdminElevationService:
    def test_elevate__stores_expiry_in_utc(self, session):
        user = UserFactory()
        expiry = datetime.now(timezone(timedelta(hours=2))).replace(
            microsecond=0
        ) + timedelta(minutes=10)

        AdminElevationService(session).elevate(user.id, expiry)

        assert session.scalar(
            select(AdminElevation.expiry).where(AdminElevation.user_id == user.id)
        ) == expiry.astimezone(timezone.utc).replace(tzinfo=None)

    def test_elevate__revokes_the_previous_elevation(self, session):
        user = UserFactory()
        service = AdminElevationService(session)
        service.elevate(user.id, _in_minutes(10))

        service.elevate(user.id, _in_minutes(20))

        revoked = session.scalars(
            select(AdminElevation.revoked_at).where(AdminElevation.user_id == user.id)
        ).all()
        assert sorted(revoked is None for revoked in revoked) == [False, True]

    def test_revoke__ends_temporary_admin(self, session):
        user = UserFactory()
        service = AdminElevationService(session)
        service.elevate(user.id, _in_minutes(10))
        assert service.is_admin(user.id) is True

        service.revoke(user.id)

        assert service.is_admin(user.id) is False

    def test_revoke__keeps_permanent_elevation(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id, expiry=None)
        service = AdminElevationService(session)

        service.revoke(user.id)

        assert service.is_admin(user.id) is True

    def test_is_admin__sees_an_elevation_made_after_an_earlier_check(self, session):
        user = UserFactory()
        service = AdminElevationService(session)
        assert service.is_admin(user.id) is False

        service.elevate(user.id, _in_minutes(10))

        assert service.is_admin(user.id) is True

    def test_is_admin__forgets_its_answer_when_a_transaction_ends(self, session):
        user = UserFactory()
        service = AdminElevationService(session)
        assert service.is_admin(user.id) is False

        with session.begin_nested():
            session.execute(insert(AdminElevation).values(id=uuid4(), user_id=user.id))

        assert service.is_admin(user.id) is True

    def test_ensure_may_change_eligibility__holds_the_eligibility_lock(self, session):
        AdminElevationService(session).ensure_may_change_eligibility(uuid4())

        locks = table("pg_locks", column("locktype"), column("pid"))
        assert session.scalar(
            select(func.count())
            .select_from(locks)
            .where(
                locks.c.locktype == "advisory",
                locks.c.pid == func.pg_backend_pid(),
            )
        )
