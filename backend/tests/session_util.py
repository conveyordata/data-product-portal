from uuid import UUID

from sqlalchemy import Table, func, literal_column, select
from sqlalchemy.orm import Session

from app.database.visibility import acting_as as as_user

__all__ = ["as_user", "commit", "row_lock_modes"]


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


def commit(session: Session) -> None:
    """Release the test's savepoint, which runs the Casbin changes queued for the commit."""
    session.commit()  # allow-commit
