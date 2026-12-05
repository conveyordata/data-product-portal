from threading import Event, Thread

import pytest
from sqlalchemy import text  # noqa: TID251
from sqlalchemy.orm import Session

from app.authorization.casbin import enforcer as enforcer_module  # noqa: TID251
from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.rules import (
    GlobalRole,
    Permission,
    ResourceRole,
    RuleScope,
)
from app.core.authz.actions import AuthorizationAction
from tests.session_util import holds, seed_rules

ANY: str = "does_not_matter"

pytestmark = pytest.mark.seeds_casbin


class TestAllows:
    def test_allows__does_not_cache_an_answer_computed_before_a_refresh(
        self, policies: CasbinEnforcer, monkeypatch
    ):
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        answers = []

        def enforce(*_: str) -> bool:
            answers.append(True)
            if len(answers) == 1:
                policies.reload()
            return True

        monkeypatch.setattr(policies._enforcer, "enforce", enforce)
        policies.allows(sub="cache_user", dom=ANY, obj=ANY, act=action)
        policies.allows(sub="cache_user", dom=ANY, obj=ANY, act=action)

        assert len(answers) == 2

    def test_allows__the_everyone_role(self, policies: CasbinEnforcer):
        allowed = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        denied = AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS

        seed_rules(Permission("*", allowed))

        assert policies.allows(sub=ANY, dom=ANY, obj=ANY, act=allowed) is True
        assert policies.allows(sub=ANY, dom=ANY, obj=ANY, act=denied) is False

    def test_allows__a_resource_role(self, policies: CasbinEnforcer):
        allowed = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        denied = AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS

        seed_rules(
            Permission("role", allowed), ResourceRole("user", "role", "resource")
        )

        assert policies.allows(sub="user", dom=ANY, obj="resource", act=allowed)
        assert not policies.allows(sub="user", dom=ANY, obj="resource", act=denied)
        assert not policies.allows(sub="user", dom=ANY, obj="other", act=allowed)

    def test_allows__a_resource_role_for_everyone(self, policies: CasbinEnforcer):
        action = AuthorizationAction.HIDDEN__DATA_PRODUCT__READ

        seed_rules(
            Permission("reader", action), ResourceRole("*", "reader", "resource")
        )

        assert policies.allows(sub="user_1", dom=ANY, obj="resource", act=action)
        assert policies.allows(sub="user_2", dom=ANY, obj="resource", act=action)
        assert not policies.allows(sub="user_1", dom=ANY, obj="other", act=action)

    def test_allows__a_data_product_role_on_its_output_ports(
        self, policies: CasbinEnforcer
    ):
        action = AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES

        seed_rules(
            Permission("role", action), ResourceRole("user", "role", "data_product")
        )

        assert policies.allows(
            sub="user", dom=ANY, obj="output_port", parent="data_product", act=action
        )
        assert not policies.allows(
            sub="user", dom=ANY, obj="output_port", parent="other", act=action
        )

    def test_allows__a_global_role(
        self, policies: CasbinEnforcer, everyone_role_permissions
    ):
        action = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

        with everyone_role_permissions(permissions=[]):
            seed_rules(Permission("role", action))
            assert not policies.allows(sub="user", dom=ANY, obj=ANY, act=action)

            seed_rules(GlobalRole("user", "role"))
            assert policies.allows(sub="user", dom=ANY, obj=ANY, act=action)

    def test_allows__a_resource_role_of_a_group(self, policies: CasbinEnforcer):
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES

        seed_rules(
            Permission("role", action),
            ResourceRole("group", "role", "data_product"),
            ResourceRole("user", "group", "*"),
            GlobalRole("user", "group"),
        )

        assert policies.allows(sub="user", dom=ANY, obj="data_product", act=action)
        assert not policies.allows(sub="user", dom=ANY, obj="other", act=action)

    def test_allows__a_global_role_of_a_group(
        self, policies: CasbinEnforcer, everyone_role_permissions
    ):
        action = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

        with everyone_role_permissions(permissions=[]):
            seed_rules(
                Permission("role", action),
                GlobalRole("group", "role"),
                ResourceRole("user", "group", "*"),
                GlobalRole("user", "group"),
            )

            assert policies.allows(sub="user", dom=ANY, obj=ANY, act=action)


class TestRefresh:
    def test_refresh__loads_the_whole_table_when_many_rules_changed(
        self, policies: CasbinEnforcer, session: Session, monkeypatch
    ):
        monkeypatch.setattr(enforcer_module, "_MAX_CHANGES_APPLIED", 1)
        loads = []
        load_policy = policies._enforcer.load_policy
        monkeypatch.setattr(
            policies._enforcer, "load_policy", lambda: loads.append(load_policy())
        )
        session.execute(
            text(
                "INSERT INTO casbin_rule (ptype, v0, v1)"
                " VALUES ('g3', 'user', 'one'), ('g3', 'user', 'two')"
            )
        )

        policies.refresh([RuleScope(GlobalRole, {"identity": "user"})])

        assert len(loads) == 1
        assert holds(GlobalRole("user", "one"))
        assert holds(GlobalRole("user", "two"))

    def test_refresh__follows_the_table_only_for_the_scopes(
        self, policies: CasbinEnforcer, session: Session
    ):
        seed_rules(ResourceRole("user", "old", "resource"), GlobalRole("user", "other"))
        session.execute(text("DELETE FROM casbin_rule WHERE v0 = 'user'"))
        session.execute(
            text(
                "INSERT INTO casbin_rule (ptype, v0, v1, v2)"
                " VALUES ('g', 'user', 'new', 'resource')"
            )
        )

        policies.refresh([RuleScope(ResourceRole, {"identity": "user"})])

        assert not holds(ResourceRole("user", "old", "resource"))
        assert holds(ResourceRole("user", "new", "resource"))
        assert holds(GlobalRole("user", "other"))
        assert (
            session.execute(
                text("SELECT count(*) FROM casbin_rule WHERE v0 = 'user'")
            ).scalar_one()
            == 1
        )

    def test_refresh__leaves_rules_of_other_kinds_alone(
        self, policies: CasbinEnforcer, session: Session
    ):
        session.execute(
            text(
                "INSERT INTO casbin_rule (ptype, v0, v1) VALUES ('g3', 'user', 'other')"
            )
        )

        policies.refresh([RuleScope(ResourceRole, {"identity": "user"})])

        assert not holds(GlobalRole("user", "other"))


class TestReload:
    def test_reload__makes_a_refresh_wait_until_it_is_done(
        self, policies: CasbinEnforcer, monkeypatch
    ):
        loading, release = Event(), Event()
        load_policy = policies._enforcer.load_policy

        def slow_load_policy() -> None:
            loading.set()
            release.wait(10)
            load_policy()

        monkeypatch.setattr(policies._enforcer, "load_policy", slow_load_policy)
        reload = Thread(target=policies.reload)
        reload.start()
        assert loading.wait(10)
        refresh = Thread(
            target=policies.refresh, args=([RuleScope(GlobalRole, {"identity": "u"})],)
        )
        refresh.start()

        refresh.join(0.1)
        assert refresh.is_alive()
        release.set()
        reload.join(10)
        refresh.join(10)
        assert not refresh.is_alive()

    def test_reload__picks_up_another_replicas_write(
        self, policies: CasbinEnforcer, session: Session
    ):
        """Regression test: a role assigned by another worker (direct DB write) is
        invisible until this replica reloads."""
        role = "staleness_role"
        user = "staleness_user"
        resource = "staleness_resource"
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES

        seed_rules(Permission(role, action))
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

        policies.reload()

        # Access is now correctly granted
        assert policies.allows(sub=user, dom="*", obj=resource, act=action) is True
