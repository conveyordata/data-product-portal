from sqlalchemy import event, func, select
from sqlalchemy_adapter import CasbinRule  # noqa: TID251

from app.authorization.casbin.adapter import RuleAdapter
from app.authorization.casbin.rules import (
    GlobalRole,
    ResourceRole,
    RuleFilter,
    add_rules,
    new_model,
)


class TestRuleAdapter:
    def test_add_policies__inserts_all_rules_in_one_statement(self, session):
        connection = session.connection()
        inserts = []
        rules = [["batch-identity", f"role-{i}", "resource"] for i in range(3)]

        def count(_conn, _cursor, statement, *_):
            if statement.lstrip().upper().startswith("INSERT"):
                inserts.append(statement)

        event.listen(connection, "before_cursor_execute", count)
        try:
            RuleAdapter(connection, create_table=False).add_policies("g", "g", rules)
        finally:
            event.remove(connection, "before_cursor_execute", count)

        stored = session.scalar(
            select(func.count()).where(CasbinRule.v0 == "batch-identity")
        )
        assert (len(inserts), stored) == (1, 3)

    def test_load_rules__leaves_the_adapter_unfiltered(self, session):
        adapter = RuleAdapter(session.connection(), create_table=False)

        adapter.load_rules(new_model(), [RuleFilter(GlobalRole, "identity", "x")])

        assert not adapter.is_filtered()

    def test_remove_rules__deletes_each_field_in_one_statement(self, session):
        connection = session.connection()
        adapter = RuleAdapter(connection, create_table=False)
        identities = [f"batch-identity-{i}" for i in range(3)]
        add_rules(adapter, [ResourceRole(i, "role", "resource") for i in identities])
        deletes = []

        def count(_conn, _cursor, statement, *_):
            if statement.lstrip().upper().startswith("DELETE"):
                deletes.append(statement)

        event.listen(connection, "before_cursor_execute", count)
        try:
            adapter.remove_rules(
                [RuleFilter(ResourceRole, "identity", i) for i in identities]
            )
        finally:
            event.remove(connection, "before_cursor_execute", count)

        stored = session.scalar(
            select(func.count()).where(CasbinRule.v0.in_(identities))
        )
        assert (len(deletes), stored) == (1, 0)
