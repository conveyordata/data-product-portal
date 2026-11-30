import pytest
from sqlalchemy import select

from app.authorization.role_assignments.global_.admin import (
    PLATFORM_ADMINS_GROUP_ID,
    AdminElevationService,
)
from app.authorization.role_assignments.global_.service import RoleAssignmentService
from app.authorization.roles.schema import Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz import CasbinPolicies
from app.core.authz.actions import AuthorizationAction
from app.events.enums import EventType
from app.events.model import Event
from tests.factories import (
    AdminElevationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    RoleFactory,
    UserFactory,
)
from tests.groups_util import group_has_member


class TestRoleAssignmentService:
    def test_grant_eligibility__adds_user_to_platform_admins(self, session):
        _platform_admins()
        user = UserFactory()

        RoleAssignmentService(session).grant_eligibility(user.email)

        assert group_has_member(session, PLATFORM_ADMINS_GROUP_ID, user.id)
        assert _may_become_admin(user)
        assert session.scalar(
            select(Event.name).where(Event.subject_id == user.id)
        ) == (EventType.ADMIN_ELIGIBILITY_GRANTED)

    def test_grant_eligibility__refuses_unknown_email(self, session):
        _platform_admins()

        with pytest.raises(LookupError):
            RoleAssignmentService(session).grant_eligibility("nobody@example.com")

    def test_grant_eligibility__restores_a_deleted_platform_admins(self, session):
        _system_account()
        user = UserFactory()

        RoleAssignmentService(session).grant_eligibility(user.email)

        assert group_has_member(session, PLATFORM_ADMINS_GROUP_ID, user.id)
        assert AdminElevationService(session).grants_eligibility(
            PLATFORM_ADMINS_GROUP_ID
        )
        assert _may_become_admin(user)

    def test_grant_eligibility__restores_the_permission_on_platform_admins(
        self, session
    ):
        _system_account()
        group = GroupFactory(id=PLATFORM_ADMINS_GROUP_ID)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            name="Can become admin",
            permissions=[AuthorizationAction.GLOBAL__CREATE_USER],
        )
        GlobalRoleAssignmentFactory(identity_id=group.id, role_id=role.id)
        user = UserFactory()

        RoleAssignmentService(session).grant_eligibility(user.email)

        assert AuthorizationAction.GLOBAL__BECOME_ADMIN in role.permissions
        assert _may_become_admin(user)

    def test_grant_eligibility__refuses_without_system_account(self, session):
        _platform_admins(with_system_account=False)
        user = UserFactory()

        with pytest.raises(LookupError):
            RoleAssignmentService(session).grant_eligibility(user.email)

        assert not group_has_member(session, PLATFORM_ADMINS_GROUP_ID, user.id)


def _platform_admins(*, with_system_account: bool = True) -> None:
    if with_system_account:
        _system_account()
    group = GroupFactory(id=PLATFORM_ADMINS_GROUP_ID)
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
