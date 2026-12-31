from threading import Event, Thread
from unittest.mock import Mock

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from sqlalchemy_adapter import CasbinRule  # noqa: TID251

from app.authorization.casbin import enforcer as enforcer_module  # noqa: TID251
from app.authorization.casbin.adapter import RuleAdapter
from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.rules import (
    MODEL_PATH,
    GlobalRole,
    Permission,
    ResourceRole,
    RuleFilter,
    add_rules,
)
from app.core.authz.actions import AuthorizationAction
from app.settings import settings
from tests.session_util import holds, seed_rules

ANY: str = "does_not_matter"
casbin_rule = CasbinRule.__table__

pytestmark = pytest.mark.seeds_casbin


class TestConstruction:
    def test_construct_enforcer__leaves_catch_up_to_the_wrapper(
        self, enforcer: CasbinEnforcer, monkeypatch
    ):
        monkeypatch.setattr(settings, "AUTHORIZER_AUTOLOAD_ENABLED", True)
        set_watcher = Mock()
        monkeypatch.setattr(enforcer_module.SyncedEnforcer, "set_watcher", set_watcher)

        casbin = CasbinEnforcer._construct_enforcer(MODEL_PATH, enforcer.adapter)

        assert casbin.is_auto_loading_running() is False
        set_watcher.assert_not_called()

    def test_init__registers_reload_on_the_watcher(
        self, enforcer: CasbinEnforcer, session: Session, monkeypatch
    ):
        watcher = Mock()
        monkeypatch.setattr(enforcer_module, "watcher_from_settings", lambda: watcher)
        monkeypatch.setattr(
            enforcer_module, "RuleAdapter", lambda engine: enforcer.adapter
        )

        # Bypass Singleton.__call__ so the session fixture keeps its instance.
        replica = type.__call__(CasbinEnforcer)

        watcher.set_update_callback.assert_called_once_with(replica.reload)
        rule = GlobalRole("watcher_user", "watcher_role")
        add_rules(_another_replica(session), [rule])
        assert (rule.ptype, *rule) not in replica.rules()
        watcher.set_update_callback.call_args.args[0]()
        assert (rule.ptype, *rule) in replica.rules()
        assert CasbinEnforcer() is enforcer


class TestAllows:
    def test_allows__does_not_cache_an_answer_computed_before_a_refresh(
        self, enforcer: CasbinEnforcer, monkeypatch
    ):
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        answers = []

        def enforce(*_: str) -> bool:
            answers.append(True)
            if len(answers) == 1:
                enforcer.reload()
            return True

        monkeypatch.setattr(enforcer._enforcer, "enforce", enforce)
        enforcer.allows(sub="cache_user", dom=ANY, obj=ANY, act=action)
        enforcer.allows(sub="cache_user", dom=ANY, obj=ANY, act=action)

        assert len(answers) == 2

    def test_allows__the_everyone_role(self, enforcer: CasbinEnforcer):
        allowed = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        denied = AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS

        seed_rules(Permission("*", allowed))

        assert enforcer.allows(sub=ANY, dom=ANY, obj=ANY, act=allowed) is True
        assert enforcer.allows(sub=ANY, dom=ANY, obj=ANY, act=denied) is False

    def test_allows__a_resource_role(self, enforcer: CasbinEnforcer):
        allowed = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES
        denied = AuthorizationAction.DATA_PRODUCT__UPDATE_SETTINGS

        seed_rules(
            Permission("role", allowed), ResourceRole("user", "role", "resource")
        )

        assert enforcer.allows(sub="user", dom=ANY, obj="resource", act=allowed)
        assert not enforcer.allows(sub="user", dom=ANY, obj="resource", act=denied)
        assert not enforcer.allows(sub="user", dom=ANY, obj="other", act=allowed)

    def test_allows__a_resource_role_for_everyone(self, enforcer: CasbinEnforcer):
        action = AuthorizationAction.HIDDEN__DATA_PRODUCT__READ

        seed_rules(
            Permission("reader", action), ResourceRole("*", "reader", "resource")
        )

        assert enforcer.allows(sub="user_1", dom=ANY, obj="resource", act=action)
        assert enforcer.allows(sub="user_2", dom=ANY, obj="resource", act=action)
        assert not enforcer.allows(sub="user_1", dom=ANY, obj="other", act=action)

    def test_allows__a_data_product_role_on_its_output_ports(
        self, enforcer: CasbinEnforcer
    ):
        action = AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES

        seed_rules(
            Permission("role", action), ResourceRole("user", "role", "data_product")
        )

        assert enforcer.allows(
            sub="user", dom=ANY, obj="output_port", parent="data_product", act=action
        )
        assert not enforcer.allows(
            sub="user", dom=ANY, obj="output_port", parent="other", act=action
        )

    def test_allows__a_global_role(
        self, enforcer: CasbinEnforcer, everyone_role_permissions
    ):
        action = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

        with everyone_role_permissions(permissions=[]):
            seed_rules(Permission("role", action))
            assert not enforcer.allows(sub="user", dom=ANY, obj=ANY, act=action)

            seed_rules(GlobalRole("user", "role"))
            assert enforcer.allows(sub="user", dom=ANY, obj=ANY, act=action)

    def test_allows__a_resource_role_of_a_group(self, enforcer: CasbinEnforcer):
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES

        seed_rules(
            Permission("role", action),
            ResourceRole("group", "role", "data_product"),
            ResourceRole("user", "group", "*"),
            GlobalRole("user", "group"),
        )

        assert enforcer.allows(sub="user", dom=ANY, obj="data_product", act=action)
        assert not enforcer.allows(sub="user", dom=ANY, obj="other", act=action)

    def test_allows__a_global_role_of_a_group(
        self, enforcer: CasbinEnforcer, everyone_role_permissions
    ):
        action = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

        with everyone_role_permissions(permissions=[]):
            seed_rules(
                Permission("role", action),
                GlobalRole("group", "role"),
                ResourceRole("user", "group", "*"),
                GlobalRole("user", "group"),
            )

            assert enforcer.allows(sub="user", dom=ANY, obj=ANY, act=action)


class TestRefresh:
    def test_refresh__loads_the_whole_table_when_many_rules_changed(
        self, enforcer: CasbinEnforcer, session: Session, monkeypatch
    ):
        monkeypatch.setattr(enforcer_module, "_MAX_CHANGES_APPLIED", 1)
        loads = []
        load_policy = enforcer._enforcer.load_policy
        monkeypatch.setattr(
            enforcer._enforcer, "load_policy", lambda: loads.append(load_policy())
        )
        add_rules(
            _another_replica(session),
            [GlobalRole("user", "one"), GlobalRole("user", "two")],
        )

        enforcer.refresh([RuleFilter(GlobalRole, "identity", "user")])

        assert len(loads) == 1
        assert holds(GlobalRole("user", "one"))
        assert holds(GlobalRole("user", "two"))

    def test_refresh__follows_the_table_only_for_the_scopes(
        self, enforcer: CasbinEnforcer, session: Session
    ):
        seed_rules(ResourceRole("user", "old", "resource"), GlobalRole("user", "other"))
        another_replica = _another_replica(session)
        another_replica.remove_rules(
            [
                RuleFilter(ResourceRole, "identity", "user"),
                RuleFilter(GlobalRole, "identity", "user"),
            ]
        )
        add_rules(another_replica, [ResourceRole("user", "new", "resource")])

        enforcer.refresh([RuleFilter(ResourceRole, "identity", "user")])

        assert not holds(ResourceRole("user", "old", "resource"))
        assert holds(ResourceRole("user", "new", "resource"))
        assert holds(GlobalRole("user", "other"))
        assert (
            session.execute(
                select(func.count()).where(casbin_rule.c.v0 == "user")
            ).scalar_one()
            == 1
        )

    def test_refresh__leaves_rules_of_other_kinds_alone(
        self, enforcer: CasbinEnforcer, session: Session
    ):
        add_rules(_another_replica(session), [GlobalRole("user", "other")])

        enforcer.refresh([RuleFilter(ResourceRole, "identity", "user")])

        assert not holds(GlobalRole("user", "other"))


class TestReload:
    def test_refresh__makes_a_reload_wait_until_it_is_done(
        self, enforcer: CasbinEnforcer, monkeypatch
    ):
        refreshing, release, loaded = Event(), Event(), Event()

        def slow_read(filters):
            refreshing.set()
            release.wait(10)
            return set()

        monkeypatch.setattr(enforcer, "_stored", slow_read)
        monkeypatch.setattr(enforcer._enforcer, "load_policy", loaded.set)
        refresh = Thread(target=enforcer.refresh, args=([],))
        reload = Thread(target=enforcer.reload)
        refresh.start()
        try:
            assert refreshing.wait(10)
            reload.start()
            assert not loaded.wait(0.1)
        finally:
            release.set()
            refresh.join(10)
            if reload.ident is not None:
                reload.join(10)
        assert loaded.is_set()
        assert not reload.is_alive()

    def test_reload__makes_a_refresh_wait_until_it_is_done(
        self, enforcer: CasbinEnforcer, monkeypatch
    ):
        loading, release = Event(), Event()
        load_policy = enforcer._enforcer.load_policy

        def slow_load_policy() -> None:
            loading.set()
            release.wait(10)
            load_policy()

        monkeypatch.setattr(enforcer._enforcer, "load_policy", slow_load_policy)
        reload = Thread(target=enforcer.reload)
        reload.start()
        assert loading.wait(10)
        refresh = Thread(
            target=enforcer.refresh, args=([RuleFilter(GlobalRole, "identity", "u")],)
        )
        refresh.start()

        refresh.join(0.1)
        assert refresh.is_alive()
        release.set()
        reload.join(10)
        refresh.join(10)
        assert not refresh.is_alive()

    def test_reload__picks_up_another_replicas_write(
        self, enforcer: CasbinEnforcer, session: Session
    ):
        role = "staleness_role"
        user = "staleness_user"
        resource = "staleness_resource"
        action = AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES

        seed_rules(Permission(role, action))
        assert enforcer.allows(sub=user, dom="*", obj=resource, act=action) is False

        add_rules(_another_replica(session), [ResourceRole(user, role, resource)])
        assert enforcer.allows(sub=user, dom="*", obj=resource, act=action) is False

        enforcer.reload()
        assert enforcer.allows(sub=user, dom="*", obj=resource, act=action) is True


def _another_replica(session: Session) -> RuleAdapter:
    return RuleAdapter(session.connection(), create_table=False)
