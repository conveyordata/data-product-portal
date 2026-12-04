from datetime import UTC, datetime, timedelta

from app.authorization.roles.schema import Role, Scope
from app.core.authz.actions import AuthorizationAction
from app.users.schema import User
from tests.factories import GlobalRoleAssignmentFactory, RoleFactory, UserFactory


def privileged_role() -> Role:
    return RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )


def eligible_user(**kwargs) -> User:
    user = UserFactory(**kwargs)
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=privileged_role().id)
    return user


def in_minutes(minutes: int) -> datetime:
    return datetime.now(UTC) + timedelta(minutes=minutes)
