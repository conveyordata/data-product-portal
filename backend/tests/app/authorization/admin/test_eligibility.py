from datetime import datetime, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, update

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.eligibility import EligibilityCheck
from app.authorization.admin.model import AdminElevation
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from tests import engine
from tests.admin_util import privileged_role
from tests.factories import (
    AdminElevationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    RoleFactory,
    UserFactory,
)
from tests.groups_util import group_has_member


class TestEligibilityCheck:
    def test_ensure_may_assign_role__reads_admin_status_after_the_lock(self, session):
        actor, role = UserFactory(), privileged_role()
        AdminElevationFactory(user_id=actor.id)
        assert AdminElevations(session).is_admin(actor.id)
        session.execute(
            update(AdminElevation)
            .where(AdminElevation.user_id == actor.id)
            .values(revoked_at=datetime.now(timezone.utc).replace(tzinfo=None))
        )

        with pytest.raises(HTTPException) as error:
            EligibilityCheck(session, actor.id).ensure_may_assign_role(
                GlobalRoleAssignment(identity_id=actor.id, role_id=role.id)
            ).add()

        assert error.value.status_code == 403

    def test_ensure_may_change_groups__holds_the_eligibility_lock(self, session):
        EligibilityCheck(session, uuid4()).ensure_may_change_groups([])

        with engine.connect() as other:
            assert not other.scalar(
                select(
                    func.pg_try_advisory_xact_lock(func.hashtext("admin_eligibility"))
                )
            )

    def test_ensure_may_change_groups__refuses_a_group_it_did_not_check(self, session):
        checked, other, user = GroupFactory(), GroupFactory(), UserFactory()

        grant = EligibilityCheck(session, user.id).ensure_may_change_groups(
            [checked.id]
        )

        with pytest.raises(ValueError, match="was not checked"):
            grant.insert_members(other.id, {user.id})
        assert not group_has_member(session, other.id, user.id)

    def test_ensure_may_change_role__reloads_the_role_after_the_lock(self, session):
        role, actor = RoleFactory(scope=Scope.GLOBAL), UserFactory()
        stale = session.get(Role, role.id)
        assert stale.description != "changed"
        session.execute(
            update(Role)
            .where(Role.id == role.id)
            .values(description="changed")
            .execution_options(synchronize_session=False)
        )

        loaded = EligibilityCheck(session, actor.id).ensure_may_change_role(role.id).row

        assert loaded is stale
        assert loaded.description == "changed"

    def test_ensure_may_change_role__checks_the_permissions_it_saves(self, session):
        role, actor = RoleFactory(scope=Scope.GLOBAL), UserFactory()
        granted = EligibilityCheck(session, actor.id).ensure_may_change_role(role.id)
        granted.row.permissions = [AuthorizationAction.GLOBAL__BECOME_ADMIN]

        with pytest.raises(HTTPException) as error:
            granted.save()
        session.expire(granted.row)

        assert error.value.status_code == 403

    def test_ensure_may_change_assignment__checks_the_role_it_saves(self, session):
        actor = UserFactory()
        assignment = GlobalRoleAssignmentFactory(
            identity_id=actor.id, role_id=RoleFactory(scope=Scope.GLOBAL).id
        )
        granted = EligibilityCheck(session, actor.id).ensure_may_change_assignment(
            assignment.id
        )
        granted.row.role_id = privileged_role().id

        with pytest.raises(HTTPException) as error:
            granted.save()
        session.expire(granted.row)

        assert error.value.status_code == 403
