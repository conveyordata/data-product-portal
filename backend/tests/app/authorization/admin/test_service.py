from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import column, func, insert, select, table, update

from app.authorization.admin.elevations import AdminElevations, eligibility_guarded
from app.authorization.admin.model import AdminElevation
from app.authorization.admin.service import AdminService, EligibilityGuardSkipped
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.actions import AuthorizationAction
from app.database.visibility import acting_as
from app.events.enums import EventType
from app.events.model import Event
from app.groups.model import GroupMembership
from tests.factories import (
    AdminElevationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    RoleFactory,
    UserFactory,
)
from tests.groups_util import group_has_member


class TestAdminService:
    def test_become_admin__stores_expiry_in_utc(self, session):
        user = _eligible_user()
        expiry = datetime.now(timezone(timedelta(hours=2))).replace(
            microsecond=0
        ) + timedelta(minutes=10)

        AdminService(session).become_admin(user.id, expiry)

        assert session.scalar(
            select(AdminElevation.expiry).where(AdminElevation.user_id == user.id)
        ) == expiry.astimezone(timezone.utc).replace(tzinfo=None)

    def test_become_admin__refuses_a_user_who_may_not_become_admin(self, session):
        user = UserFactory()

        with pytest.raises(HTTPException) as error:
            AdminService(session).become_admin(user.id, _in_minutes(10))

        assert error.value.status_code == 403
        assert AdminElevations(session).is_admin(user.id) is False

    def test_ensure_may_change_groups__holds_the_eligibility_lock(self, session):
        AdminService(session).ensure_may_change_groups(uuid4(), [])

        locks = table("pg_locks", column("locktype"), column("pid"))
        assert session.scalar(
            select(func.count())
            .select_from(locks)
            .where(
                locks.c.locktype == "advisory",
                locks.c.pid == func.pg_backend_pid(),
            )
        )

    def test_ensure_may_change_groups__allows_the_write_it_guards(self, session):
        group, user = GroupFactory(), UserFactory()

        with acting_as(session, user.id):
            AdminService(session).ensure_may_change_groups(user.id, [group.id])
            session.add(GroupMembership(group_id=group.id, member_identity_id=user.id))
            session.flush()

        assert group_has_member(session, group.id, user.id)

    def test_ensure_may_change_groups__marks_only_the_current_transaction(
        self, session
    ):
        AdminService(session).ensure_may_change_groups(uuid4(), [])
        assert eligibility_guarded(session)

        session.rollback()

        assert not eligibility_guarded(session)

    def test_require_guard_for_flush__refuses_an_unguarded_insert(self, session):
        group, user = GroupFactory(), UserFactory()

        with acting_as(session, user.id):
            membership = GroupMembership(group_id=group.id, member_identity_id=user.id)
            session.add(membership)
            with pytest.raises(EligibilityGuardSkipped):
                session.flush()
            session.expunge(membership)

    def test_require_guard_for_flush__checks_a_write_flushed_after_acting_ends(
        self, session
    ):
        group, user = GroupFactory(), UserFactory()
        with acting_as(session, user.id):
            membership = GroupMembership(group_id=group.id, member_identity_id=user.id)
            session.add(membership)

        with pytest.raises(EligibilityGuardSkipped):
            session.flush()
        session.expunge(membership)

    def test_require_guard_for_flush__allows_an_unguarded_delete(self, session):
        group, user = GroupFactory(), UserFactory()
        GroupMembershipFactory(group=group, member=user)
        membership = session.get(GroupMembership, (group.id, user.id))

        with acting_as(session, user.id):
            session.delete(membership)
            session.flush()

        assert not group_has_member(session, group.id, user.id)

    def test_require_guard_for_statement__refuses_an_unguarded_insert(self, session):
        group, user = GroupFactory(), UserFactory()

        with acting_as(session, user.id), pytest.raises(EligibilityGuardSkipped):
            session.execute(
                insert(GroupMembership).values(
                    group_id=group.id, member_identity_id=user.id
                )
            )

    def test_require_guard_for_statement__refuses_an_unguarded_update(self, session):
        role, user = RoleFactory(scope=Scope.GLOBAL), UserFactory()

        with acting_as(session, user.id), pytest.raises(EligibilityGuardSkipped):
            session.execute(
                update(Role).where(Role.id == role.id).values(description="changed")
            )

    def test_recover_admin__makes_the_user_admin_for_an_hour(self, session):
        _system_account()
        user = UserFactory()

        AdminService(session).recover_admin(user.email)

        assert AdminElevations(session).is_admin(user.id)
        assert session.scalar(
            select(AdminElevation.expiry).where(AdminElevation.user_id == user.id)
        ) <= datetime.now(timezone.utc).replace(tzinfo=None) + timedelta(hours=1)
        assert (
            session.scalar(select(Event.name).where(Event.subject_id == user.id))
            == EventType.ADMIN_ACCESS_RECOVERED
        )

    def test_recover_admin__refuses_unknown_email(self, session):
        _system_account()

        with pytest.raises(LookupError):
            AdminService(session).recover_admin("nobody@example.com")

    def test_recover_admin__refuses_without_system_account(self, session):
        user = UserFactory()

        with pytest.raises(LookupError):
            AdminService(session).recover_admin(user.email)

        assert not AdminElevations(session).is_admin(user.id)


def _system_account() -> None:
    user = UserFactory(external_id=SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
    AdminElevationFactory(user_id=user.id, expiry=None)


def _in_minutes(minutes: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def _eligible_user():
    user = UserFactory()
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
    return user
