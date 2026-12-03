from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select, update

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.model import AdminElevation
from app.authorization.admin.service import AdminService
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.actions import AuthorizationAction
from app.events.enums import EventType
from app.events.model import Event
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


class TestAdminService:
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
            AdminService(session).ensure_may_assign_role(
                actor.id, GlobalRoleAssignment(identity_id=actor.id, role_id=role.id)
            )

        assert error.value.status_code == 403

    def test_ensure_may_change_groups__holds_the_eligibility_lock(self, session):
        AdminService(session).ensure_may_change_groups(uuid4(), [])

        with engine.connect() as other:
            assert not other.scalar(
                select(
                    func.pg_try_advisory_xact_lock(func.hashtext("admin_eligibility"))
                )
            )

    def test_ensure_may_change_groups__grants_the_member_writes(self, session):
        group, user = GroupFactory(), UserFactory()

        grant = AdminService(session).ensure_may_change_groups(user.id, [group.id])

        assert grant.insert_members(group.id, {user.id}) == [user.id]
        assert group_has_member(session, group.id, user.id)
        assert grant.remove_members(group.id, {user.id}) == [user.id]
        assert not group_has_member(session, group.id, user.id)

    def test_ensure_may_change_groups__refuses_a_group_it_did_not_check(self, session):
        checked, other, user = GroupFactory(), GroupFactory(), UserFactory()

        grant = AdminService(session).ensure_may_change_groups(user.id, [checked.id])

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

        loaded = AdminService(session).ensure_may_change_role(actor.id, role.id).row

        assert loaded is stale
        assert loaded.description == "changed"

    def test_ensure_may_change_role__checks_the_permissions_it_saves(self, session):
        role, actor = RoleFactory(scope=Scope.GLOBAL), UserFactory()
        granted = AdminService(session).ensure_may_change_role(actor.id, role.id)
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
        granted = AdminService(session).ensure_may_change_assignment(
            actor.id, assignment.id
        )
        granted.row.role_id = privileged_role().id

        with pytest.raises(HTTPException) as error:
            granted.save()
        session.expire(granted.row)

        assert error.value.status_code == 403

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

    def test_recover_admin__ignores_email_case(self, session):
        _system_account()
        user = UserFactory(email="Jane.Doe@Example.com")

        AdminService(session).recover_admin("jane.doe@example.com")

        assert AdminElevations(session).is_admin(user.id)

    def test_recover_admin__prefers_the_exact_email(self, session):
        _system_account()
        UserFactory(email="jane.doe@example.com")
        exact = UserFactory(email="Jane.Doe@example.com")

        AdminService(session).recover_admin("Jane.Doe@example.com")

        assert AdminElevations(session).is_admin(exact.id)

    def test_recover_admin__refuses_an_ambiguous_email(self, session):
        _system_account()
        first = UserFactory(email="jane.doe@example.com")
        second = UserFactory(email="Jane.Doe@example.com")

        with pytest.raises(LookupError, match="Several users"):
            AdminService(session).recover_admin("JANE.DOE@example.com")

        assert not AdminElevations(session).is_admin(first.id)
        assert not AdminElevations(session).is_admin(second.id)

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
