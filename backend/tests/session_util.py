from collections.abc import Iterator
from contextlib import contextmanager
from uuid import UUID

from sqlalchemy import Table, event, func, literal_column, select
from sqlalchemy.orm import Session

from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.rules import (
    Rule,
    RuleFilter,
    add_rules,
)
from app.authorization.casbin.sources import all_rules
from app.database.visibility import acting_as as as_user
from tests import engine

__all__ = [
    "as_user",
    "commit",
    "holds",
    "recorded_selects",
    "row_lock_modes",
    "rules_out_of_step",
    "seed_rules",
]


def row_lock_modes(session: Session, table: Table, id: UUID) -> set[str]:
    """The row locks held on a row, e.g. {"For Update"}, as seen by pgrowlocks."""
    (key,) = table.primary_key
    locks = func.pgrowlocks(table.name).table_valued("locked_row", "modes")
    ctid = select(literal_column("ctid")).where(key == id).scalar_subquery()
    return set(
        session.scalars(
            select(func.unnest(locks.c.modes)).where(locks.c.locked_row == ctid)
        )
    )


@contextmanager
def recorded_selects() -> Iterator[list[str]]:
    statements: list[str] = []

    def record(conn, cursor, statement, *_):
        if statement.lstrip().upper().startswith("SELECT"):
            statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", record)


def holds(rule: Rule) -> bool:
    return (rule.ptype, *map(str, rule)) in CasbinEnforcer().rules()


def commit(session: Session) -> None:
    session.commit()  # allow-commit


def seed_rules(*rules: Rule) -> None:
    enforcer = CasbinEnforcer()
    add_rules(enforcer.adapter, rules)
    enforcer.refresh(
        RuleFilter(type(rule), type(rule)._fields[0], str(rule[0])) for rule in rules
    )


def rules_out_of_step(session: Session) -> dict[str, list[tuple[str, ...]]]:
    held = CasbinEnforcer().rules()
    session.flush()
    built = {(rule.ptype, *map(str, rule)) for rule in all_rules(session)}
    return {
        name: sorted(rules)
        for name, rules in (("stale", held - built), ("missing", built - held))
        if rules
    }
