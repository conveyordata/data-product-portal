from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import column, func, select, table

from app.authorization.admin.model import AdminElevation
from app.authorization.admin.service import PLATFORM_ADMINS_EXTERNAL_ID, AdminService
from app.authorization.admin.status import AdminStatus
from app.authorization.roles.schema import Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz import CasbinPolicies
from app.core.authz.actions import AuthorizationAction
from app.events.enums import EventType
from app.events.model import Event
from app.groups.model import Group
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
        assert AdminStatus(session).is_admin(user.id) is False

    def test_become_admin__revokes_the_previous_elevation(self, session):
        user = _eligible_user()
        service = AdminService(session)
        service.become_admin(user.id, _in_minutes(10))

        service.become_admin(user.id, _in_minutes(20))

        revoked = session.scalars(
            select(AdminElevation.revoked_at).where(AdminElevation.user_id == user.id)
        ).all()
        assert sorted(revoked is None for revoked in revoked) == [False, True]

    def test_become_admin__is_seen_after_an_earlier_check(self, session):
        user = _eligible_user()
        status = AdminStatus(session)
        assert status.is_admin(user.id) is False

        AdminService(session).become_admin(user.id, _in_minutes(10))

        assert status.is_admin(user.id) is True

    def test_revoke__ends_temporary_admin(self, session):
        user = _eligible_user()
        service = AdminService(session)
        service.become_admin(user.id, _in_minutes(10))
        assert AdminStatus(session).is_admin(user.id) is True

        service.revoke(user.id)

        assert AdminStatus(session).is_admin(user.id) is False

    def test_revoke__keeps_permanent_elevation(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id, expiry=None)

        AdminService(session).revoke(user.id)

        assert AdminStatus(session).is_admin(user.id) is True

    def test_ensure_may_change_eligibility__holds_the_eligibility_lock(self, session):
        AdminService(session).ensure_may_change_eligibility(uuid4())

        locks = table("pg_locks", column("locktype"), column("pid"))
        assert session.scalar(
            select(func.count())
            .select_from(locks)
            .where(
                locks.c.locktype == "advisory",
                locks.c.pid == func.pg_backend_pid(),
            )
        )

    def test_grant_eligibility__adds_user_to_platform_admins(self, session):
        _platform_admins()
        user = UserFactory()

        AdminService(session).grant_eligibility(user.email)

        assert group_has_member(session, _platform_admins_id(session), user.id)
        assert _may_become_admin(user)
        assert session.scalar(
            select(Event.name).where(Event.subject_id == user.id)
        ) == (EventType.ADMIN_ELIGIBILITY_GRANTED)

    def test_grant_eligibility__keeps_members_when_nothing_to_restore(self, session):
        _platform_admins()
        member = UserFactory()
        GroupMembershipFactory(
            group=session.get(Group, _platform_admins_id(session)), member=member
        )
        user = UserFactory()

        AdminService(session).grant_eligibility(user.email)

        assert group_has_member(session, _platform_admins_id(session), member.id)
        assert _may_become_admin(member)

    def test_grant_eligibility__refuses_unknown_email(self, session):
        _platform_admins()

        with pytest.raises(LookupError):
            AdminService(session).grant_eligibility("nobody@example.com")

    def test_grant_eligibility__restores_a_deleted_platform_admins(self, session):
        _system_account()
        user = UserFactory()

        AdminService(session).grant_eligibility(user.email)

        assert group_has_member(session, _platform_admins_id(session), user.id)
        assert _may_become_admin(user)

    def test_grant_eligibility__restores_from_a_clean_slate(self, session):
        _system_account()
        group = GroupFactory(external_id=PLATFORM_ADMINS_EXTERNAL_ID)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            name="Can become admin",
            permissions=[AuthorizationAction.GLOBAL__CREATE_USER],
        )
        GlobalRoleAssignmentFactory(identity_id=group.id, role_id=role.id)
        bystander = UserFactory()
        GroupMembershipFactory(group=group, member=bystander)
        GlobalRoleAssignmentFactory(identity_id=bystander.id, role_id=role.id)
        user = UserFactory()

        AdminService(session).grant_eligibility(user.email)

        assert role.permissions == [AuthorizationAction.GLOBAL__CREATE_USER]
        assert not group_has_member(session, group.id, bystander.id)
        assert not _may_become_admin(bystander)
        assert _may_become_admin(user)

    def test_grant_eligibility__replaces_a_renamed_role(self, session):
        _system_account()
        group = GroupFactory(external_id=PLATFORM_ADMINS_EXTERNAL_ID)
        renamed = RoleFactory(
            scope=Scope.GLOBAL,
            name="Renamed",
            permissions=[AuthorizationAction.GLOBAL__CREATE_USER],
        )
        GlobalRoleAssignmentFactory(identity_id=group.id, role_id=renamed.id)
        user = UserFactory()

        AdminService(session).grant_eligibility(user.email)

        assert renamed.permissions == [AuthorizationAction.GLOBAL__CREATE_USER]
        assert _may_become_admin(user)

    def test_grant_eligibility__refuses_without_system_account(self, session):
        _platform_admins(with_system_account=False)
        user = UserFactory()

        with pytest.raises(LookupError):
            AdminService(session).grant_eligibility(user.email)

        assert not group_has_member(session, _platform_admins_id(session), user.id)


def _platform_admins(*, with_system_account: bool = True) -> None:
    if with_system_account:
        _system_account()
    group = GroupFactory(external_id=PLATFORM_ADMINS_EXTERNAL_ID)
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )
    GlobalRoleAssignmentFactory(identity_id=group.id, role_id=role.id)


def _system_account() -> None:
    user = UserFactory(external_id=SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
    AdminElevationFactory(user_id=user.id, expiry=None)


def _may_become_admin(user) -> bool:
    return CasbinPolicies().allows(
        sub=str(user.id),
        dom="*",
        obj="*",
        act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
    )


def _in_minutes(minutes: int) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)


def _eligible_user():
    user = UserFactory()
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
    return user


def _platform_admins_id(session):
    return session.scalar(
        select(Group.id).where(Group.external_id == PLATFORM_ADMINS_EXTERNAL_ID)
    )
