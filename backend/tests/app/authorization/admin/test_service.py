from datetime import datetime, timedelta, timezone
from uuid import uuid4

import pytest
from fastapi import HTTPException
from sqlalchemy import func, insert, select, update

from app.authorization.admin.elevations import AdminElevations
from app.authorization.admin.model import AdminElevation
from app.authorization.admin.service import AdminService, EligibilityGuardSkipped
from app.authorization.role_assignments.global_.model import GlobalRoleAssignment
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Scope
from app.core.auth.auth import SYSTEM_ACCOUNT_BOT_EXTERNAL_ID
from app.core.authz.authorization import CasbinPolicies
from app.database.visibility import acting_as
from app.events.enums import EventType
from app.events.model import Event
from app.groups.model import GroupMembership
from tests import engine
from tests.admin_util import privileged_role
from tests.factories import (
    AdminElevationFactory,
    GroupFactory,
    GroupMembershipFactory,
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
            AdminService(session).ensure_may_assign_role(actor.id, role.id)

        assert error.value.status_code == 403

    def test_ensure_may_change_groups__holds_the_eligibility_lock(self, session):
        AdminService(session).ensure_may_change_groups(uuid4(), [])

        with engine.connect() as other:
            assert not other.scalar(
                select(
                    func.pg_try_advisory_xact_lock(func.hashtext("admin_eligibility"))
                )
            )

    def test_ensure_may_change_groups__allows_the_write_it_guards(self, session):
        group, user = GroupFactory(), UserFactory()

        with acting_as(session, user.id):
            AdminService(session).ensure_may_change_groups(user.id, [group.id])
            session.add(GroupMembership(group_id=group.id, member_identity_id=user.id))
            session.flush()

        assert group_has_member(session, group.id, user.id)

    def test_ensure_may_change_groups__guards_only_the_current_transaction(
        self, session
    ):
        group, user = GroupFactory(), UserFactory()
        AdminService(session).ensure_may_change_groups(user.id, [group.id])

        session.rollback()

        with acting_as(session, user.id):
            membership = GroupMembership(group_id=group.id, member_identity_id=user.id)
            session.add(membership)
            with pytest.raises(EligibilityGuardSkipped):
                session.flush()
            session.expunge(membership)

    def test_ensure_may_change_groups__guards_beyond_a_savepoint(self, session):
        group, first, second = GroupFactory(), UserFactory(), UserFactory()

        with acting_as(session, first.id):
            AdminService(session).ensure_may_change_groups(first.id, [group.id])
            with session.begin_nested():
                session.add(
                    GroupMembership(group_id=group.id, member_identity_id=first.id)
                )
            session.add(
                GroupMembership(group_id=group.id, member_identity_id=second.id)
            )
            session.flush()

        assert group_has_member(session, group.id, second.id)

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

    def test_require_guard_for_flush__refuses_an_unguarded_update(self, session):
        role, user = RoleFactory(scope=Scope.GLOBAL), UserFactory()
        loaded = session.get(Role, role.id)

        with acting_as(session, user.id):
            loaded.description = "changed"
            with pytest.raises(EligibilityGuardSkipped):
                session.flush()
            session.expire(loaded)

    def test_require_guard_for_flush__refuses_an_unguarded_assignment(self, session):
        role, user = RoleFactory(scope=Scope.GLOBAL), UserFactory()

        with acting_as(session, user.id):
            assignment = GlobalRoleAssignment(identity_id=user.id, role_id=role.id)
            session.add(assignment)
            with pytest.raises(EligibilityGuardSkipped):
                session.flush()
            session.expunge(assignment)

    def test_require_guard_for_flush__allows_an_unguarded_delete(self, session):
        group, user = GroupFactory(), UserFactory()
        GroupMembershipFactory(group=group, member=user)
        membership = session.get(GroupMembership, (group.id, user.id))

        with acting_as(session, user.id):
            session.delete(membership)
            session.flush()
        CasbinPolicies().revoke_group_memberships(memberships=[(user.id, group.id)])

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
