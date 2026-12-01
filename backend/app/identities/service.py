from datetime import datetime
from typing import Any, Iterable, TypeVar
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.identities.model import Identity
from app.identities.schema_response import IdentityBatchCreateError
from app.shared.schema import ORMModel

CreateSchema = TypeVar("CreateSchema", bound=ORMModel)


def get_identity_display_name(identity: Identity) -> str:
    # Local imports to avoid circular dependencies
    from app.groups.model import Group
    from app.machine_users.model import MachineUser
    from app.users.model import User

    if isinstance(identity, User):
        return f"{identity.first_name} {identity.last_name}"

    if isinstance(identity, (Group, MachineUser)):
        return identity.display_name

    raise ValueError(f"Unsupported identity type: {identity.type}")


def ensure_identity_not_deactivated(identity_id: UUID, db: Session) -> None:
    ensure_identities_not_deactivated([identity_id], db)


def ensure_identities_not_deactivated(
    identity_ids: Iterable[UUID], db: Session
) -> None:
    from app.users.model import User

    users = User.__table__
    deactivated: Iterable[datetime | None] = db.scalars(
        select(users.c.deactivated_at)
        .where(users.c.id.in_(identity_ids))
        .with_for_update()
    )
    if any(deactivated_at is not None for deactivated_at in deactivated):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is deactivated",
        )


def validate_batch_create_items(
    items: list[Any],
    schema: type[CreateSchema],
) -> tuple[list[CreateSchema], list[IdentityBatchCreateError]]:
    """
    Validates a batch of items against a provided schema and returns both the validated
    items and a list of errors for invalid items.

    "try`-`except`" ruff validation is suppressed because `ValidationError` is raised for each invalid item,
    and we want to collect all errors without stopping the validation process.
    """
    validated_items: list[CreateSchema] = []
    errors: list[IdentityBatchCreateError] = []

    for item in items:
        try:
            validated_items.append(schema.model_validate(item))
        except ValidationError as exception:  # noqa: PERF203
            errors.append(
                IdentityBatchCreateError(
                    item=item,
                    errors=[error["msg"] for error in exception.errors()],
                )
            )

    return validated_items, errors
