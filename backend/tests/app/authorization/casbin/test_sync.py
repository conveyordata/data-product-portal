from collections.abc import Iterable
from uuid import UUID

import pytest
from sqlalchemy import event, select
from sqlalchemy.orm import Session
from sqlalchemy_adapter import CasbinRule  # noqa: TID251

from app.authorization.casbin.adapter import RuleAdapter
from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.rules import ResourceRole
from app.authorization.casbin.sources import (
    DATA_PRODUCT_READER_ROLE,
    OUTPUT_PORT_READER_ROLE,
    all_rules,
)
from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.model import Role
from app.authorization.roles.schema import Prototype, Scope
from app.authorization.sync import AuthorizationSync
from app.core.authz import Authorization
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.model import OutputPortAccessFunction
from tests import session_factory
from tests.admin_util import privileged_role
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import commit, holds, rules_out_of_step, seed_rules


class TestAuthorizationSync:
    def test_rebuild__writes_every_rule_kind(self, session):
        resource_role = RoleFactory(
            scope="data_product",
            permissions=[
                AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES,
                AuthorizationAction.DATA_PRODUCT__DELETE,
            ],
        )
        global_role = RoleFactory(
            scope="global", permissions=[AuthorizationAction.GLOBAL__CREATE_USER]
        )
        domain_role = RoleFactory(
            scope="domain", permissions=[AuthorizationAction.DOMAIN__CREATE_USER]
        )
        AdminElevationFactory(user_id=UserFactory().id)
        global_user = UserFactory()
        GlobalRoleAssignmentFactory(identity_id=global_user.id, role_id=global_role.id)

        discoverable = DataProductFactory(visibility=DataProductVisibility.DISCOVERABLE)
        hidden = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        member = UserFactory()
        DataProductRoleAssignmentFactory(
            identity_id=member.id,
            data_product_id=discoverable.id,
            role_id=resource_role.id,
        )
        DataProductRoleAssignmentFactory(
            identity_id=UserFactory().id,
            data_product_id=hidden.id,
            role_id=resource_role.id,
            decision=DecisionStatus.PENDING,
        )

        OutputPortFactory(
            data_product=hidden, access_function=OutputPortAccessFunction.PRIVATE
        )
        open_output_port = OutputPortFactory(data_product=hidden)
        output_port_user = UserFactory()
        DatasetRoleAssignmentFactory(
            output_port=open_output_port,
            user_id=output_port_user.id,
            role_id=resource_role.id,
        )
        DatasetRoleAssignmentFactory(
            output_port=open_output_port,
            user_id=UserFactory().id,
            role_id=resource_role.id,
            decision=DecisionStatus.PENDING,
        )

        group = GroupFactory()
        group_member = UserFactory()
        GroupMembershipFactory(group=group, member=group_member)

        domain = DomainFactory()
        DomainRoleAssignmentFactory(
            domain_id=domain.id, identity_id=group.id, role_id=domain_role.id
        )

        seed_rules(ResourceRole("x", "y", "z"))

        AuthorizationSync.rebuild(session)

        built_in_roles = {
            (role.scope, role.prototype): role
            for role in session.scalars(
                select(Role).where(Role.prototype != Prototype.CUSTOM)
            )
        }
        assert set(built_in_roles) == {
            (Scope.DATA_PRODUCT, Prototype.OWNER),
            (Scope.DATASET, Prototype.OWNER),
            (Scope.DOMAIN, Prototype.OWNER),
            (Scope.GLOBAL, Prototype.EVERYONE),
        }
        data_product_owner = built_in_roles[(Scope.DATA_PRODUCT, Prototype.OWNER)]
        output_port_owner = built_in_roles[(Scope.DATASET, Prototype.OWNER)]
        domain_owner = built_in_roles[(Scope.DOMAIN, Prototype.OWNER)]
        everyone = built_in_roles[(Scope.GLOBAL, Prototype.EVERYONE)]
        resource_role_id = str(resource_role.id)
        assert _rules(session) == {
            *_policies(data_product_owner.id, data_product_owner.permissions),
            *_policies(output_port_owner.id, output_port_owner.permissions),
            *_policies(domain_owner.id, domain_owner.permissions),
            *_policies(domain_role.id, domain_role.permissions),
            *_policies("*", everyone.permissions),
            *_policies(resource_role.id, resource_role.permissions),
            *_policies(global_role.id, global_role.permissions),
            *_policies(
                DATA_PRODUCT_READER_ROLE,
                [AuthorizationAction.HIDDEN__DATA_PRODUCT__READ],
            ),
            *_policies(
                OUTPUT_PORT_READER_ROLE, [AuthorizationAction.HIDDEN__OUTPUT_PORT__READ]
            ),
            ("g3", str(global_user.id), str(global_role.id), None),
            ("g", "*", DATA_PRODUCT_READER_ROLE, str(discoverable.id)),
            ("g", str(member.id), resource_role_id, str(discoverable.id)),
            ("g", "*", OUTPUT_PORT_READER_ROLE, str(open_output_port.id)),
            (
                "g",
                str(output_port_user.id),
                resource_role_id,
                str(open_output_port.id),
            ),
            ("g", str(group_member.id), str(group.id), "*"),
            ("g3", str(group_member.id), str(group.id), None),
            ("g2", str(group_member.id), str(group.id), "*"),
            ("g2", str(group.id), str(domain_role.id), str(domain.id)),
        }

    def test_rebuild__removes_rows_it_does_not_build(self, session):
        session.add(CasbinRule(ptype="g2", v0="user", v1="role", v2="domain"))
        session.flush()

        AuthorizationSync.rebuild(session)

        assert ("g2", "user", "role", "domain") not in _rules(session)

    def test_rebuild__writes_no_admin_rules(self, session):
        AdminElevationFactory(user_id=UserFactory().id, expiry=None)
        admin_group = GroupFactory()
        eligible = privileged_role()
        GlobalRoleAssignmentFactory(identity_id=admin_group.id, role_id=eligible.id)
        group_member = UserFactory()
        GroupMembershipFactory(group=admin_group, member=group_member)

        AuthorizationSync.rebuild(session)

        assert not [
            rule for rule in _rules(session) if rule[0] == "g3" and rule[2] == "*"
        ]
        assert Authorization(session).has_access(
            sub=str(group_member.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
        )
        assert not Authorization(session).has_access(
            sub=str(group_member.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__UPDATE_CONFIGURATION,
        )

    def test_rebuild__keeps_discoverable_data_products(self, session):
        existing = len(session.query(CasbinRule).all())

        for _ in range(5):
            DataProductFactory(visibility=DataProductVisibility.DISCOVERABLE)
            DataProductFactory(visibility=DataProductVisibility.HIDDEN)

        assert len(session.query(CasbinRule).all()) == 5 + existing, (
            "factories write one reader rule per Discoverable Data Product"
        )

        AuthorizationSync.rebuild(session)

        assert len(session.query(CasbinRule).all()) == 5 + existing, (
            "rebuild keeps exactly those reader rules"
        )

    def test_rebuild__syncs_group_data_product_access(self, session):
        user = UserFactory()
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=user)

        data_product = DataProductFactory()
        role = RoleFactory(
            scope="data_product",
            permissions=[AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity=group,
            data_product=data_product,
            role=role,
        )

        AuthorizationSync.rebuild(session)
        assert Authorization(session).has_access(
            sub=str(user.id),
            dom=str(data_product.domain_id),
            obj=str(data_product.id),
            act=AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES,
        )
        assert holds(ResourceRole(str(user.id), str(group.id), "*"))
        assert not holds(
            ResourceRole(str(user.id), str(group.id), str(data_product.id))
        )

    def test_rebuild__syncs_group_domain_access(self, session):
        domain = DomainFactory()
        group = GroupFactory()
        member = UserFactory()
        GroupMembershipFactory(group=group, member=member)
        action = AuthorizationAction.DOMAIN__CREATE_USER
        DomainRoleAssignmentFactory(
            domain_id=domain.id,
            identity_id=group.id,
            role_id=RoleFactory(scope=Scope.DOMAIN, permissions=[action]).id,
        )
        other = DomainFactory()

        def allowed(dom: str) -> bool:
            return Authorization(session).has_access(
                sub=str(member.id), dom=dom, obj=dom, act=action
            )

        for synced in ("on write", "after rebuild"):
            assert allowed(str(domain.id)), synced
            assert not allowed(str(other.id)), synced
            assert not allowed("*"), synced
            AuthorizationSync.rebuild(session)

    def test_rebuild__syncs_group_global_access(self, session):
        user = UserFactory()
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=user)

        action = AuthorizationAction.DATA_PRODUCT__DELETE
        role = RoleFactory(
            scope="global",
            permissions=[action],
        )
        GlobalRoleAssignmentFactory(
            identity=group,
            role=role,
        )

        AuthorizationSync.rebuild(session)

        assert Authorization(session).has_access(
            sub=str(user.id), dom="*", obj="*", act=action
        )

    def test_rebuild__revokes_access_after_membership_removal(self, session):
        user = UserFactory()
        group = GroupFactory()
        membership = GroupMembershipFactory(group=group, member=user)

        data_product = DataProductFactory()
        role = RoleFactory(
            scope="data_product",
            permissions=[AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES],
        )
        DataProductRoleAssignmentFactory(
            identity=group,
            data_product=data_product,
            role=role,
        )

        AuthorizationSync.rebuild(session)

        assert Authorization(session).has_access(
            sub=str(user.id),
            dom=str(data_product.domain_id),
            obj=str(data_product.id),
            act=AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES,
        )

        session.delete(membership)
        session.flush()
        AuthorizationSync.rebuild(session)

        assert not Authorization(session).has_access(
            sub=str(user.id),
            dom=str(data_product.domain_id),
            obj=str(data_product.id),
            act=AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES,
        )


class TestAuthorizationSyncChanges:
    def test_invalidate__grants_the_role_only_after_the_commit(self, session):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment.decision = DecisionStatus.APPROVED

        AuthorizationSync(session).invalidate(assignment)
        assert not _granted(assignment)
        commit(session)

        assert _granted(assignment)
        assert not rules_out_of_step(session)

    def test_invalidate__grants_nothing_after_a_rollback(self, session):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment_id = assignment.id
        assignment.decision = DecisionStatus.APPROVED

        AuthorizationSync(session).invalidate(assignment)
        session.rollback()
        commit(session)

        assert not _granted(session.get(DataProductRoleAssignment, assignment_id))
        assert not rules_out_of_step(session)

    def test_invalidate__reads_the_rows_when_committing(self, session):
        assignment = _assignment(DecisionStatus.PENDING)

        AuthorizationSync(session).invalidate(assignment)
        assignment.decision = DecisionStatus.APPROVED
        commit(session)

        assert _granted(assignment)

    def test_invalidate__replaces_the_grant_of_the_previous_role(self, session):
        assignment = _assignment(DecisionStatus.APPROVED)

        assignment.role = RoleFactory(scope=Scope.DATA_PRODUCT)
        AuthorizationSync(session).invalidate(assignment)
        commit(session)

        assert _granted(assignment)
        assert not rules_out_of_step(session)

    def test_invalidate__locks_before_reading_the_rules(self, session):
        AuthorizationSync(session).invalidate(_assignment(DecisionStatus.APPROVED))
        statements: list[str] = []
        event.listen(
            session.connection(),
            "before_cursor_execute",
            lambda _conn, _cursor, statement, *_: statements.append(statement),
        )

        commit(session)

        assert "set_config" in statements[0]
        assert "pg_advisory_xact_lock" in statements[1]

    @pytest.mark.commits
    def test_invalidate__stores_the_committed_rows_when_overlapping_writes_commit_in_reverse(
        self,
    ):
        data_product_id = DataProductFactory().id
        first, second, rolled_back = (
            _grant(_assignment(DecisionStatus.PENDING, data_product_id))
            for _ in range(3)
        )
        sessions = [session_factory() for _ in range(3)]
        try:
            for writer, grant in zip(
                sessions, (first, second, rolled_back), strict=True
            ):
                _approve(writer, grant)

            sessions[1].commit()  # allow-commit
            sessions[2].rollback()
            sessions[0].commit()  # allow-commit
        finally:
            for writer in sessions:
                writer.close()

        with session_factory() as reader:
            stored = _stored_rules(reader)
            assert stored == {
                (rule.ptype, *map(str, rule)) for rule in all_rules(reader)
            }
        assert {first, second} <= stored
        assert rolled_back not in stored

    def test_invalidate__fails_the_commit_when_storing_fails(
        self, session, monkeypatch
    ):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment_id = assignment.id
        assignment.decision = DecisionStatus.APPROVED
        monkeypatch.setattr(RuleAdapter, "remove_rules", _fail)

        AuthorizationSync(session).invalidate(assignment)
        with pytest.raises(RuntimeError):
            commit(session)
        session.rollback()

        assignment = session.get(DataProductRoleAssignment, assignment_id)
        assert assignment.decision == DecisionStatus.PENDING
        assert not _granted(assignment)

    def test_invalidate__commits_when_refreshing_memory_fails(
        self, session, monkeypatch
    ):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment.decision = DecisionStatus.APPROVED
        monkeypatch.setattr(CasbinEnforcer, "refresh", _fail)

        AuthorizationSync(session).invalidate(assignment)
        commit(session)

        assert not _granted(assignment)
        assert (
            "g",
            str(assignment.identity_id),
            str(assignment.role_id),
            str(assignment.data_product_id),
        ) in _rules(session)
        monkeypatch.undo()
        AuthorizationSync(session).invalidate(assignment)
        commit(session)

    def test_invalidate__waits_for_the_outer_commit(self, session):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment.decision = DecisionStatus.APPROVED

        AuthorizationSync(session).invalidate(assignment)
        with session.begin_nested():
            pass

        assert not _granted(assignment)

    def test_invalidate__logs_rules_not_written_when_committing_over_an_open_savepoint(
        self, session, caplog
    ):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment.decision = DecisionStatus.APPROVED

        AuthorizationSync(session).invalidate(assignment)
        session.begin_nested()
        session.get_transaction().commit()  # allow-commit

        assert not _granted(assignment)
        assert "Casbin rules were not written" in caplog.text
        AuthorizationSync(session).invalidate(assignment)
        commit(session)

    def test_invalidate__writes_the_rules_when_session_commit_closes_a_savepoint(
        self, session
    ):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment.decision = DecisionStatus.APPROVED

        AuthorizationSync(session).invalidate(assignment)
        session.begin_nested()
        commit(session)

        assert _granted(assignment)

    def test_invalidate__logs_nothing_when_the_rules_were_written(
        self, session, caplog
    ):
        assignment = _assignment(DecisionStatus.PENDING)
        assignment.decision = DecisionStatus.APPROVED

        AuthorizationSync(session).invalidate(assignment)
        with session.begin_nested():
            pass
        commit(session)

        assert _granted(assignment)
        assert "Casbin rules were not written" not in caplog.text

    def test_invalidate__replaces_the_permissions_of_the_everyone_role(self, session):
        everyone = session.scalars(
            select(Role).where(Role.prototype == Prototype.EVERYONE)
        ).one()
        everyone.permissions = [AuthorizationAction.GLOBAL__CREATE_USER]

        AuthorizationSync(session).invalidate(everyone)
        commit(session)

        assert not rules_out_of_step(session)

    def test_invalidate__replaces_the_rules_of_a_removed_membership(self, session):
        membership = GroupMembershipFactory()
        session.delete(membership)

        AuthorizationSync(session).invalidate(membership)
        commit(session)

        assert not rules_out_of_step(session)

    def test_invalidate__replaces_whether_everyone_reads(self, session):
        data_product = DataProductFactory(visibility=DataProductVisibility.DISCOVERABLE)
        data_product.visibility = DataProductVisibility.HIDDEN

        AuthorizationSync(session).invalidate(data_product)
        commit(session)

        assert not rules_out_of_step(session)

    def test_invalidate__drops_every_rule_naming_a_deleted_group(self, session):
        group = GroupFactory()
        GroupMembershipFactory(group=group)
        GlobalRoleAssignmentFactory(
            identity_id=group.id, role_id=RoleFactory(scope=Scope.GLOBAL).id
        )
        DataProductRoleAssignmentFactory(
            identity_id=group.id,
            data_product_id=DataProductFactory().id,
            role_id=RoleFactory(scope=Scope.DATA_PRODUCT).id,
        )
        session.delete(group)

        AuthorizationSync(session).invalidate(group)
        commit(session)

        assert not rules_out_of_step(session)


def _assignment(decision: DecisionStatus, data_product_id: UUID | None = None):
    return DataProductRoleAssignmentFactory(
        identity_id=UserFactory().id,
        data_product_id=data_product_id or DataProductFactory().id,
        role_id=RoleFactory(scope=Scope.DATA_PRODUCT).id,
        decision=decision,
    )


def _grant(assignment: DataProductRoleAssignment) -> tuple[str, ...]:
    return (
        "g",
        str(assignment.identity_id),
        str(assignment.role_id),
        str(assignment.data_product_id),
    )


def _approve(session: Session, grant: tuple[str, ...]) -> None:
    _, identity_id, role_id, data_product_id = grant
    assignment = session.scalars(
        select(DataProductRoleAssignment).where(
            DataProductRoleAssignment.identity_id == UUID(identity_id),
            DataProductRoleAssignment.role_id == UUID(role_id),
            DataProductRoleAssignment.data_product_id == UUID(data_product_id),
        )
    ).one()
    assignment.decision = DecisionStatus.APPROVED
    AuthorizationSync(session).invalidate(assignment)


def _stored_rules(session: Session) -> set[tuple[str, ...]]:
    columns = select(
        CasbinRule.ptype,
        CasbinRule.v0,
        CasbinRule.v1,
        CasbinRule.v2,
        CasbinRule.v3,
        CasbinRule.v4,
        CasbinRule.v5,
    )
    return {
        tuple(value for value in row if value is not None)
        for row in session.execute(columns)
    }


def _fail(*_: object) -> None:
    raise RuntimeError("Casbin unavailable")


def _granted(assignment: DataProductRoleAssignment) -> bool:
    return holds(
        ResourceRole(
            str(assignment.identity_id),
            str(assignment.role_id),
            str(assignment.data_product_id),
        )
    )


def _rules(session) -> set[tuple[str | None, ...]]:
    return {
        (rule.ptype, rule.v0, rule.v1, rule.v2)
        for rule in session.scalars(select(CasbinRule))
    }


def _policies(
    subject: object, actions: Iterable[AuthorizationAction]
) -> set[tuple[str | None, ...]]:
    return {("p", str(subject), str(action), None) for action in actions}
