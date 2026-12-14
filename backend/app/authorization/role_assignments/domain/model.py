import uuid
from typing import TYPE_CHECKING
from uuid import uuid4

from sqlalchemy import UUID, Column, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.webhooks.events import DomainRoleAssignmentEvent
from app.database.database import Base
from app.database.event_mixin import EventTrackedMixin
from app.shared.model import BaseORM

if TYPE_CHECKING:
    from app.authorization.roles.model import Role
    from app.configuration.domains.model import Domain
    from app.identities.model import Identity


class DomainRoleAssignment(Base, BaseORM, EventTrackedMixin):
    __tablename__ = "role_assignments_domain"
    __table_args__ = (
        UniqueConstraint("domain_id", "identity_id", name="unique_domain_assignment"),
    )

    id = Column(UUID, primary_key=True, default=uuid4)
    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id"))
    domain: Mapped["Domain"] = relationship(
        back_populates="role_assignments", foreign_keys=[domain_id], lazy="joined"
    )
    identity_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("identities.id"))
    identity: Mapped["Identity"] = relationship(
        back_populates="domain_roles", foreign_keys=[identity_id], lazy="joined"
    )
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("roles.id"))
    role: Mapped["Role"] = relationship(foreign_keys=[role_id], lazy="joined")

    def to_event(self) -> DomainRoleAssignmentEvent:
        return DomainRoleAssignmentEvent(
            id=self.id, domain_id=self.domain_id, identity_id=self.identity_id
        )
