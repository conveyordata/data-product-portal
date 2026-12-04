from datetime import UTC, datetime, timedelta
from typing import cast

import pytest
from sqlalchemy import text  # noqa: TID251
from sqlalchemy.orm import Session

from app.core.authz.actions import AuthorizationAction
from app.core.authz.authorization import Authorization, CasbinPolicies
from app.core.authz.rules import (
    GlobalRole,
    Permission,
    ResourceRole,
    Rule,
    RuleScope,
)
from app.data_products.output_ports.enums import OutputPortAccessFunction
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import plant

ANY: str = "does_not_matter"
ANY_ACT: AuthorizationAction = cast("AuthorizationAction", 0)

pytestmark = pytest.mark.seeds_casbin


class TestHasAccess:
    @staticmethod
    def _has_access(session, member, port, act: AuthorizationAction) -> bool:
        return Authorization(session).has_access(
            sub=str(member.id),
            dom=str(port.data_product.domain_id),
            obj=str(port.id),
            parent=str(port.data_product_id),
            act=act,
        )

    def test_has_access__consumer_member_through_a_group_reads_invite_only_output_port(
        self, session
    ):
        member = UserFactory()
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=member)
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=group.id,
            data_product_id=consumer.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        port = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        InputPortFactory(consuming_abstract_data_product=consumer, output_port=port)

        assert self._has_access(
            session, member, port, AuthorizationAction.HIDDEN__OUTPUT_PORT__READ
        )

    def test_has_access__consuming_grants_no_other_action(self, session):
        member = UserFactory()
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=member.id,
            data_product_id=consumer.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        port = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        InputPortFactory(consuming_abstract_data_product=consumer, output_port=port)

        assert not self._has_access(
            session, member, port, AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES
        )

    def test_has_access__allows_elevated_admin(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)
        port = OutputPortFactory()

        assert self._has_access(
            session, user, port, AuthorizationAction.OUTPUT_PORT__DELETE
        )

    def test_has_access__admin_alone_does_not_grant_become_admin(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)

        assert not Authorization(session).has_access(
            sub=str(user.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
        )

    @pytest.mark.parametrize(
        "elevation",
        [
            {"expiry": datetime.now(UTC) - timedelta(seconds=1)},
            {"revoked_at": datetime.now(UTC)},
        ],
        ids=["expired", "revoked"],
    )
    def test_has_access__denies_ended_elevation(self, session, elevation):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id, **elevation)
        port = OutputPortFactory()

        assert not self._has_access(
            session, user, port, AuthorizationAction.OUTPUT_PORT__DELETE
        )


class TestAuthorization:
    def test_allows__the_everyone_role(self, policies: CasbinPolicies):
        allowed = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        denied = AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS

        plant(Permission("*", allowed))

        assert policies.allows(sub=ANY, dom=ANY, obj=ANY, act=allowed) is True
        assert policies.allows(sub=ANY, dom=ANY, obj=ANY, act=denied) is False

    def test_allows__a_resource_role(self, policies: CasbinPolicies):
        allowed = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        denied = AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS

        plant(Permission("role", allowed), ResourceRole("user", "role", "resource"))

        assert policies.allows(sub="user", dom=ANY, obj="resource", act=allowed)
        assert not policies.allows(sub="user", dom=ANY, obj="resource", act=denied)
        assert not policies.allows(sub="user", dom=ANY, obj="other", act=allowed)

    def test_allows__a_resource_role_for_everyone(self, policies: CasbinPolicies):
        action = AuthorizationAction.HIDDEN__DATA_PRODUCT__READ

        plant(Permission("reader", action), ResourceRole("*", "reader", "resource"))

        assert policies.allows(sub="user_1", dom=ANY, obj="resource", act=action)
        assert policies.allows(sub="user_2", dom=ANY, obj="resource", act=action)
        assert not policies.allows(sub="user_1", dom=ANY, obj="other", act=action)

    def test_allows__a_data_product_role_on_its_output_ports(
        self, policies: CasbinPolicies
    ):
        action = AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES

        plant(Permission("role", action), ResourceRole("user", "role", "data_product"))

        assert policies.allows(
            sub="user", dom=ANY, obj="output_port", parent="data_product", act=action
        )
        assert not policies.allows(
            sub="user", dom=ANY, obj="output_port", parent="other", act=action
        )

    def test_allows__a_global_role(
        self, policies: CasbinPolicies, everyone_role_permissions
    ):
        action = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

        with everyone_role_permissions(permissions=[]):
            plant(Permission("role", action))
            assert not policies.allows(sub="user", dom=ANY, obj=ANY, act=action)

            plant(GlobalRole("user", "role"))
            assert policies.allows(sub="user", dom=ANY, obj=ANY, act=action)

    def test_allows__a_resource_role_of_a_group(self, policies: CasbinPolicies):
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES

        plant(
            Permission("role", action),
            ResourceRole("group", "role", "data_product"),
            ResourceRole("user", "group", "*"),
            GlobalRole("user", "group"),
        )

        assert policies.allows(sub="user", dom=ANY, obj="data_product", act=action)
        assert not policies.allows(sub="user", dom=ANY, obj="other", act=action)

    def test_allows__a_global_role_of_a_group(
        self, policies: CasbinPolicies, everyone_role_permissions
    ):
        action = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

        with everyone_role_permissions(permissions=[]):
            plant(
                Permission("role", action),
                GlobalRole("group", "role"),
                ResourceRole("user", "group", "*"),
                GlobalRole("user", "group"),
            )

            assert policies.allows(sub="user", dom=ANY, obj=ANY, act=action)


class TestReplaceMatching:
    def test_replace_matching__replaces_only_the_matching_rules(
        self, policies: CasbinPolicies
    ):
        plant(ResourceRole("user", "old", "resource"), GlobalRole("user", "other"))

        policies.replace_matching(
            [RuleScope(ResourceRole, (("identity", "user"), ("resource", "resource")))],
            [ResourceRole("user", "new", "resource")],
        )

        assert not policies.has_resource_role(
            user_id="user", role_id="old", resource_id="resource"
        )
        assert policies.has_resource_role(
            user_id="user", role_id="new", resource_id="resource"
        )
        assert policies.has_global_role(user_id="user", role_id="other")

    def test_replace_matching__removes_rules_another_worker_wrote(
        self, policies: CasbinPolicies, session: Session
    ):
        session.execute(
            text(
                "INSERT INTO casbin_rule (ptype, v0, v1, v2)"
                " VALUES ('g', 'user', 'role', 'resource')"
            )
        )

        policies.replace_matching(
            [RuleScope(ResourceRole, (("identity", "user"),))], []
        )

        assert not session.execute(
            text("SELECT 1 FROM casbin_rule WHERE v0 = 'user'")
        ).all()


class TestCrossWorkerStaleness:
    def test_auto_reload_resolves_stale_policy(
        self, policies: CasbinPolicies, session: Session
    ):
        """Regression test: a role assigned by another worker (direct DB write) is
        invisible until the enforcer reloads and the TTL cache expires."""
        role = "staleness_role"
        user = "staleness_user"
        resource = "staleness_resource"
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES

        plant(Permission(role, action))
        assert policies.allows(sub=user, dom="*", obj=resource, act=action) is False

        # Another worker writes the assignment directly to DB, bypassing the enforcer
        session.execute(
            text(
                "INSERT INTO casbin_rule (ptype, v0, v1, v2) VALUES ('g', :u, :r, :obj)"
            ),
            {"u": user, "r": role, "obj": resource},
        )

        # In-memory is stale: still denied despite the DB change
        assert policies.allows(sub=user, dom="*", obj=resource, act=action) is False

        # Simulate start_auto_load_policy firing and the TTL cache expiring
        policies._enforcer.load_policy()
        policies._cache.clear()

        # Access is now correctly granted
        assert policies.allows(sub=user, dom="*", obj=resource, act=action) is True


class TestReplaceAll:
    def test_replace_all__changes_nothing_when_in_sync(self, policies: CasbinPolicies):
        rules: set[Rule] = {
            Permission("role", AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES),
            ResourceRole("user", "role", "resource"),
            ResourceRole("user", "group", "*"),
            GlobalRole("user", "group"),
        }

        policies.replace_all(rules)
        policies._enforcer.load_policy()

        assert policies.replace_all(rules) == (0, 0)

    def test_replace_all__keeps_the_table_state_when_saving_fails(
        self, policies: CasbinPolicies, monkeypatch
    ):
        action = AuthorizationAction.GLOBAL__CREATE_USER
        permission = Permission("group", action)
        policies.replace_all({permission, GlobalRole("member", "group")})

        def fail() -> None:
            raise RuntimeError("database unavailable")

        monkeypatch.setattr(policies._enforcer, "save_policy", fail)
        with pytest.raises(RuntimeError):
            policies.replace_all({permission})

        assert policies.allows(sub="member", dom="*", obj="*", act=action)

    def test_replace_all__removes_duplicate_and_unloaded_rows(
        self, policies: CasbinPolicies, session: Session
    ):
        kept = ("member", "group")
        stale = ("member", "other-group")
        self._insert_global_roles(session, kept, kept, stale, stale)
        policies._enforcer.load_policy()
        self._insert_global_roles(session, ("member", "unloaded-group"))
        policies.replace_all({GlobalRole("member", "group")})

        rows = session.execute(
            text("SELECT v1 FROM casbin_rule WHERE ptype='g3' AND v0='member'")
        ).all()
        assert [row.v1 for row in rows] == ["group"]

    @staticmethod
    def _insert_global_roles(session: Session, *rows: tuple[str, str]) -> None:
        for member, group in rows:
            session.execute(
                text("INSERT INTO casbin_rule (ptype, v0, v1) VALUES ('g3', :m, :g)"),
                {"m": member, "g": group},
            )
