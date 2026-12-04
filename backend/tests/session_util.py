from uuid import UUID

from sqlalchemy import Table, text  # noqa: TID251
from sqlalchemy.orm import Session

from app.core.authz import CasbinPolicies
from app.core.authz.rules import Rule, RuleScope
from app.database.visibility import acting_as as as_user

__all__ = ["as_user", "commit", "plant", "row_lock_modes"]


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


def commit(session: Session) -> None:
    """Release the test's savepoint, which runs the Casbin changes queued for the commit."""
    session.commit()  # allow-commit


def plant(*rules: Rule) -> None:
    """Write Casbin rules without the rows they stand for, in `seeds_casbin` tests."""
    policies = CasbinPolicies()
    with policies._adapter.session_local() as session, session.begin():
        policies.store(session, (), rules)
    policies.refresh(
        RuleScope(type(rule), tuple(zip(rule._fields, map(str, rule))))
        for rule in rules
    )
