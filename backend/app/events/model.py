import uuid
from typing import TYPE_CHECKING

from sqlalchemy import UUID, Enum, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.data_products.output_ports.announcements.model import Announcement
from app.database.database import Base
from app.shared.model import BaseORM
from app.users.notifications.model import Notification

from .enums import EventEntityType

if TYPE_CHECKING:
    from app.data_products.model import DataProduct
    from app.data_products.output_ports.model import OutputPort
    from app.data_products.technical_assets.model import TechnicalAsset
    from app.explorations.model import Exploration
    from app.identities.model import Identity
    from app.users.model import User


class Event(Base, BaseORM):
    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String)
    deleted_subject_identifier: Mapped[str] = mapped_column(nullable=True)
    subject_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    deleted_target_identifier: Mapped[str | None] = mapped_column(nullable=True)
    target_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    subject_type: Mapped[EventEntityType | None] = mapped_column(
        Enum(EventEntityType, native_enum=False)
    )
    target_type: Mapped[EventEntityType | None] = mapped_column(
        Enum(EventEntityType, native_enum=False)
    )
    deleted_actor_identifier: Mapped[str | None] = mapped_column(String)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    actor: Mapped["User | None"] = relationship(
        "User",
        primaryjoin="foreign(Event.actor_id) == User.id",
        back_populates="events",
    )

    notifications: Mapped[list[Notification]] = relationship(
        "Notification",
        back_populates="event",
        foreign_keys="Notification.event_id",
        lazy="raise",
    )

    # Conditional relationships based on subject_type
    data_product: Mapped["DataProduct"] = relationship(
        primaryjoin="or_(and_(Event.subject_id == "
        "foreign(DataProduct.id), Event.subject_type == 'DATA_PRODUCT'), "
        "and_(Event.target_id == foreign(DataProduct.id), "
        "Event.target_type == 'DATA_PRODUCT'))",
    )
    user: Mapped["User"] = relationship(
        primaryjoin="or_(and_(Event.subject_id == "
        "foreign(User.id), Event.subject_type == 'USER')"
        ",and_(Event.target_id == foreign(User.id), "
        "Event.target_type == 'USER'))",
    )
    identity: Mapped["Identity"] = relationship(
        primaryjoin="or_(and_(Event.subject_id == "
        "foreign(Identity.id), Event.subject_type == 'IDENTITY'), "
        "and_(Event.target_id == foreign(Identity.id), "
        "Event.target_type == 'IDENTITY'))",
    )
    output_port: Mapped["OutputPort"] = relationship(
        primaryjoin="or_(and_(Event.subject_id == foreign(OutputPort.id),"
        " Event.subject_type == 'OUTPUT_PORT'),"
        "and_(Event.target_id == foreign(OutputPort.id),"
        " Event.target_type == 'OUTPUT_PORT'))",
    )
    technical_asset: Mapped["TechnicalAsset"] = relationship(
        primaryjoin="or_(and_(Event.subject_id == "
        "foreign(TechnicalAsset.id), Event.subject_type == 'TECHNICAL_ASSET'),"
        "and_(Event.target_id == foreign(TechnicalAsset.id),"
        " Event.target_type == 'TECHNICAL_ASSET'))",
    )
    exploration: Mapped["Exploration"] = relationship(
        primaryjoin="or_(and_(Event.subject_id == "
        "foreign(Exploration.id), Event.subject_type == 'EXPLORATION'), "
        "and_(Event.target_id == foreign(Exploration.id), "
        "Event.target_type == 'EXPLORATION'))",
    )
    announcement: Mapped[Announcement | None] = relationship(
        primaryjoin="and_(Event.target_id == foreign(Announcement.id), "
        "Event.target_type == 'ANNOUNCEMENT')",
        lazy="joined",
    )
