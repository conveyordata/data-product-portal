from sqlalchemy import update

from app.authorization.roles.model import Role
from app.authorization.roles.schema import Scope, UpdateRole
from app.authorization.roles.service import RoleService
from app.core.authz.actions import AuthorizationAction
from tests.factories import RoleFactory, UserFactory


class TestRoleService:
    def test_update_role__uses_the_role_it_finds_after_the_lock(self, session):
        role = RoleFactory(
            scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )
        actor = UserFactory()
        loaded = session.get(Role, role.id)
        session.execute(
            update(Role)
            .where(Role.id == role.id)
            .values(permissions=[AuthorizationAction.GLOBAL__DELETE_USER])
            .execution_options(synchronize_session=False)
        )

        updated = RoleService(session).update_role(
            loaded.id, UpdateRole(description="renamed"), actor=actor
        )

        assert updated.permissions == [AuthorizationAction.GLOBAL__DELETE_USER]
