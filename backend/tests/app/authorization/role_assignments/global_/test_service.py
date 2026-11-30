import pytest
from sqlalchemy import select

from app.authorization.role_assignments.global_.admin import PLATFORM_ADMINS_GROUP_ID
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
        assert CasbinPolicies().allows(
            sub=str(user.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
        )
        assert session.scalar(
            select(Event.name).where(Event.subject_id == user.id)
        ) == (EventType.ADMIN_ELIGIBILITY_GRANTED)

    def test_grant_eligibility__refuses_unknown_email(self, session):
        _platform_admins()

        with pytest.raises(LookupError):
            RoleAssignmentService(session).grant_eligibility("nobody@example.com")

    def test_grant_eligibility__refuses_when_platform_admins_is_gone(self, session):
        _system_account()
        user = UserFactory()

        with pytest.raises(LookupError):
            RoleAssignmentService(session).grant_eligibility(user.email)

    def test_grant_eligibility__refuses_when_platform_admins_grants_nothing(
        self, session
    ):
        _system_account()
        GroupFactory(id=PLATFORM_ADMINS_GROUP_ID)
        user = UserFactory()

        with pytest.raises(LookupError):
            RoleAssignmentService(session).grant_eligibility(user.email)

        assert not group_has_member(session, PLATFORM_ADMINS_GROUP_ID, user.id)


def _platform_admins() -> None:
    _system_account()
    group = GroupFactory(id=PLATFORM_ADMINS_GROUP_ID)
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )
    GlobalRoleAssignmentFactory(identity_id=group.id, role_id=role.id)


def _system_account() -> None:
    user = UserFactory(external_id=SYSTEM_ACCOUNT_BOT_EXTERNAL_ID)
    AdminElevationFactory(user_id=user.id, expiry=None)
