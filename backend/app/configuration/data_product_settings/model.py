import uuid
from typing import TYPE_CHECKING

from sqlalchemy import UUID, Column, Enum, ForeignKey, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.configuration.data_product_settings.enums import (
    DataProductSettingScope,
    DataProductSettingType,
)
from app.core.webhooks.events import DataProductSettingValueEvent
from app.database.database import Base
from app.database.event_mixin import EventTrackedMixin
from app.shared.model import BaseORM

if TYPE_CHECKING:
    from app.data_products.model import DataProduct
    from app.data_products.output_ports.model import OutputPort


class DataProductSettingValue(Base, BaseORM, EventTrackedMixin):
    __tablename__ = "data_products_settings_values"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    value = Column(String)

    # Foreign keys
    data_product_setting_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("data_product_settings.id")
    )
    data_product_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("data_products.id"), nullable=True
    )
    output_port_id: Mapped[uuid.UUID] = mapped_column(
        "dataset_id", ForeignKey("datasets.id"), nullable=True
    )

    # Relationships
    data_product_setting: Mapped["DataProductSetting"] = relationship(
        back_populates="data_product_setting_value",
        order_by="DataProductSetting.name",
        lazy="joined",
    )
    data_product: Mapped["DataProduct"] = relationship(
        back_populates="data_product_settings",
        order_by="DataProduct.name",
        lazy="raise",
    )
    output_port: Mapped["OutputPort"] = relationship(
        back_populates="data_product_settings",
        order_by="OutputPort.name",
        lazy="raise",
    )

    def to_event(self) -> DataProductSettingValueEvent:
        event_id = self.data_product_id
        if not event_id:
            raise ValueError(
                "Missing data_product_id for data product setting value event"
            )
        return DataProductSettingValueEvent(
            id=self.id,
            data_product_id=event_id,
        )


class DataProductSetting(Base, BaseORM):
    __tablename__ = "data_product_settings"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    namespace = Column(String)
    name = Column(String)
    tooltip = Column(String)
    type: Mapped[DataProductSettingType | None] = mapped_column(
        Enum(DataProductSettingType)
    )
    category = Column(String)
    default = Column(String)
    order = Column(Integer)
    scope: Mapped[DataProductSettingScope | None] = mapped_column(
        Enum(DataProductSettingScope)
    )

    # Relationships
    data_product_setting_value: Mapped[list["DataProductSettingValue"]] = relationship(
        back_populates="data_product_setting",
        cascade="all, delete-orphan",
        order_by="DataProductSettingValue.data_product_id",
        lazy="raise",
    )
