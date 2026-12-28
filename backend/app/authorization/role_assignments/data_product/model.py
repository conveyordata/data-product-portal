import uuid
from datetime import datetime
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import UUID, Column, Enum, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.authorization.role_assignments.enums import DecisionStatus
from app.core.webhooks.events import DataProductRoleAssignmentEvent
from app.database.database import Base
from app.database.event_mixin import EventTrackedMixin
from app.shared.model import BaseORM, UTCDateTime, utcnow

if TYPE_CHECKING:
    from app.authorization.roles.model import Role
    from app.data_products.model import DataProduct
    from app.identities.model import Identity
    from app.users.model import User


class DataProductRoleAssignment(Base, BaseORM, EventTrackedMixin):
    __tablename__ = "role_assignments_data_product"
    __table_args__ = (
        UniqueConstraint(
            "data_product_id", "identity_id", name="unique_data_product_assignment"
        ),
    )

    id = Column(UUID, primary_key=True, default=uuid4)
    data_product_id: Mapped[uuid.UUID] = mapped_column(
        "data_product_id", ForeignKey("data_products.id")
    )
    data_product: Mapped["DataProduct"] = relationship(foreign_keys=[data_product_id])
    identity_id: Mapped[uuid.UUID] = mapped_column(
        "identity_id", ForeignKey("identities.id")
    )
    identity: Mapped["Identity"] = relationship(
        back_populates="data_product_roles", foreign_keys=[identity_id]
    )
    role_id: Mapped[uuid.UUID] = mapped_column("role_id", ForeignKey("roles.id"))
    role: Mapped["Role"] = relationship(foreign_keys=[role_id])
    decision: Mapped[DecisionStatus] = mapped_column(
        Enum(DecisionStatus), default=DecisionStatus.PENDING
    )

    requested_on: Mapped[datetime | None] = mapped_column(
        UTCDateTime(), server_default=utcnow()
    )
    requested_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    requested_by: Mapped["User"] = relationship(foreign_keys=[requested_by_id])
    decided_on: Mapped[datetime | None] = mapped_column(UTCDateTime())
    decided_by_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    decided_by: Mapped["User"] = relationship(foreign_keys=[decided_by_id])

    def to_event(self) -> DataProductRoleAssignmentEvent:
        return DataProductRoleAssignmentEvent(
            id=self.id,
            data_product_id=self.data_product_id,
            identity_id=self.identity_id,
        )
