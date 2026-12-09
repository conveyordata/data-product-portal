import uuid
from datetime import datetime
from typing import TYPE_CHECKING, Any, Iterable, Optional, Sequence

from fastapi import HTTPException, status
from sqlalchemy import UUID, Boolean, Column, ForeignKey, String, func, select
from sqlalchemy.ext.associationproxy import AssociationProxy, association_proxy
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.database import ensure_exists
from app.events.model import Event
from app.identities.model import Identity
from app.identities.type import IdentityType
from app.shared.model import UTCDateTime

if TYPE_CHECKING:
    from app.authorization.role_assignments.output_port.model import (
        DatasetRoleAssignment,
    )
    from app.data_products.output_port_technical_assets_link.model import (
        TechnicalAssetOutputPortAssociation,
    )
    from app.data_products.output_ports.model import (
        OutputPort,
    )
    from app.explorations.model import Exploration
    from app.users.notifications.model import Notification


class User(Identity):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("identities.id", ondelete="CASCADE"),
        primary_key=True,
    )
    email: Mapped[Optional[str]] = mapped_column(String, unique=True)
    first_name: Mapped[Optional[str]] = mapped_column(String)
    last_name: Mapped[Optional[str]] = mapped_column(String)
    events: Mapped[list[Event]] = relationship(
        "Event",
        back_populates="actor",
        primaryjoin="User.id == foreign(Event.actor_id)",
        passive_deletes="all",
        lazy="raise",
    )

    has_seen_tour = Column(Boolean, default=False, nullable=False)
    deactivated_at: Mapped[datetime | None] = mapped_column(
        UTCDateTime(), nullable=True
    )

    notifications: Mapped[list["Notification"]] = relationship(
        back_populates="user",
        foreign_keys="Notification.user_id",
        lazy="raise",
    )

    explorations: Mapped[list["Exploration"]] = relationship(
        foreign_keys="Exploration.owner_id", back_populates="owner", lazy="raise"
    )

    # Relationships - Datasets
    dataset_roles: Mapped[list["DatasetRoleAssignment"]] = relationship(
        foreign_keys="DatasetRoleAssignment.user_id",
        back_populates="user",
        cascade="all, delete-orphan",
        # Deliberately lazy:
        #  - Used in limited cases, only on a single user
        #  - Complicates get_authenticated_user
        lazy="select",
    )
    datasets: AssociationProxy[list["OutputPort"]] = association_proxy(
        "dataset_roles", "dataset"
    )

    # Relationships - Data outputs
    requested_dataoutputs: Mapped[list["TechnicalAssetOutputPortAssociation"]] = (
        relationship(
            foreign_keys="TechnicalAssetOutputPortAssociation.requested_by_id",
            back_populates="requested_by",
            lazy="raise",
        )
    )
    denied_dataoutputs: Mapped[list["TechnicalAssetOutputPortAssociation"]] = (
        relationship(
            foreign_keys="TechnicalAssetOutputPortAssociation.denied_by_id",
            back_populates="denied_by",
            lazy="raise",
        )
    )
    approved_dataoutputs: Mapped[list["TechnicalAssetOutputPortAssociation"]] = (
        relationship(
            foreign_keys="TechnicalAssetOutputPortAssociation.approved_by_id",
            back_populates="approved_by",
            lazy="raise",
        )
    )

    __mapper_args__ = {
        "polymorphic_identity": IdentityType.USER.value,
    }

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, User):
            return NotImplemented
        if self.id is None or other.id is None:
            return self is other
        return self.id == other.id

    def __hash__(self) -> int:
        return hash(self.id) if self.id is not None else id(self)


def ensure_user_exists(
    user_id: uuid.UUID, db: Session, options: Sequence[Any] = ()
) -> User:
    return ensure_exists(user_id, db, User, options=options)


def ensure_user_active(identity_id: uuid.UUID, db: Session) -> None:
    ensure_users_active([identity_id], db)


def ensure_users_active(identity_ids: Iterable[uuid.UUID], db: Session) -> None:
    deactivated: Iterable[datetime | None] = db.scalars(
        select(User.__table__.c.deactivated_at)
        .where(User.__table__.c.id.in_(identity_ids))
        .with_for_update()
    )
    if any(deactivated_at is not None for deactivated_at in deactivated):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="User is deactivated",
        )


def lock_user_email(db: Session, email: str) -> None:
    db.execute(
        select(
            func.pg_advisory_xact_lock(
                func.hashtext("user_email"), func.hashtext(func.lower(email))
            )
        )
    )
