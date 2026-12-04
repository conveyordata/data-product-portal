from uuid import UUID

from sqlalchemy import Table, text  # noqa: TID251
from sqlalchemy.orm import Session

from app.core.authz.authorization import CasbinPolicies  # noqa: TID251
from app.core.authz.rules import GlobalRole, ResourceRole, Rule, RuleScope
from app.database.visibility import acting_as as as_user

__all__ = ["as_user", "commit", "holds", "row_lock_modes", "seed_rules"]


def row_lock_modes(session: Session, table: Table, id: UUID) -> set[str]:
    """The row locks held on a row, e.g. {"For Update"}, as seen by pgrowlocks."""
    return set(
        session.scalars(
            text(
                f"select unnest(locks.modes) from pgrowlocks('{table.name}') locks"  # noqa: S608
                f" join {table.name} on {table.name}.ctid = locks.locked_row"
                f" where {table.name}.id = :id"
            ),
            {"id": id},
        )
    )


def holds(rule: ResourceRole | GlobalRole) -> bool:
    """Whether this worker's Casbin holds the rule."""
    return CasbinPolicies()._enforcer.has_named_grouping_policy(
        rule.ptype, *map(str, rule)
    )


def commit(session: Session) -> None:
    session.commit()  # allow-commit


def seed_rules(*rules: Rule) -> None:
    policies = CasbinPolicies()
    with policies._adapter.session_local() as session, session.begin():
        policies.store(session, (), rules)
    policies.refresh(
        RuleScope(type(rule), tuple(zip(rule._fields, map(str, rule))))
        for rule in rules
    )
