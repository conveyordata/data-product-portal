from uuid import UUID

from sqlalchemy import Table, func, literal_column, select
from sqlalchemy.orm import Session

from app.authorization.casbin.enforcer import CasbinEnforcer  # noqa: TID251
from app.authorization.casbin.rules import (
    Filter,
    GlobalRole,
    ResourceRole,
    Rule,
    casbin_values,
)
from app.authorization.casbin.sources import all_rules
from app.database.visibility import acting_as as as_user

__all__ = [
    "as_user",
    "commit",
    "holds",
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


def holds(rule: ResourceRole | GlobalRole) -> bool:
    return CasbinEnforcer()._enforcer.has_named_grouping_policy(
        rule.ptype, *map(str, rule)
    )


def commit(session: Session) -> None:
    session.commit()  # allow-commit


def seed_rules(*rules: Rule) -> None:
    enforcer = CasbinEnforcer()
    for rule in rules:
        enforcer._table.add_policy(rule.ptype[0], rule.ptype, casbin_values(rule))
    enforcer.refresh(
        Filter(type(rule), type(rule)._fields[0], str(rule[0])) for rule in rules
    )


def rules_out_of_step(session: Session) -> dict[str, list[tuple[str, ...]]]:
    model = CasbinEnforcer()._enforcer.get_model()
    held = {
        (ptype, *rule)
        for section in ("p", "g")
        for ptype in model[section]
        for rule in model[section][ptype].policy
    }
    session.flush()
    built = {(rule.ptype, *casbin_values(rule)) for rule in all_rules(session)}
    return {
        name: sorted(rules)
        for name, rules in (("stale", held - built), ("missing", built - held))
        if rules
    }
