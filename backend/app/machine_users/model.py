import uuid
from typing import Any, Sequence

from sqlalchemy import UUID, CheckConstraint, ForeignKey, String, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from app.database.database import ensure_exists
from app.identities.model import Identity
from app.identities.type import IdentityType


class MachineUser(Identity):
    __tablename__ = "machine_users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identities.id", ondelete="CASCADE"),
        primary_key=True,
    )
    display_name: Mapped[str] = mapped_column(String, nullable=False)
    data_product_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("data_products.id"),
        nullable=True,
        index=True,
    )
    token_hash: Mapped[str | None] = mapped_column(
        String,
        CheckConstraint(
            "token_hash IS NULL OR data_product_id IS NOT NULL",
            name="ck_machine_users_token_requires_scope",
        ),
        nullable=True,
        unique=True,
    )

    __mapper_args__ = {
        "polymorphic_identity": IdentityType.MACHINE_USER.value,
    }


def ensure_machine_user_exists(
    machine_user_id: uuid.UUID,
    db: Session,
    options: Sequence[Any] = (),
) -> MachineUser:
    return ensure_exists(machine_user_id, db, MachineUser, options=options)


def find_machine_user_by_token_hash(db: Session, token_hash: str) -> MachineUser | None:
    return db.scalar(select(MachineUser).where(MachineUser.token_hash == token_hash))


def machine_user_scope(db: Session, identity_id: uuid.UUID) -> uuid.UUID | None:
    return db.scalar(
        select(MachineUser.data_product_id).where(MachineUser.id == identity_id)
    )
