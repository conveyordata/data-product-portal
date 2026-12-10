import uuid
from typing import TYPE_CHECKING

from sqlalchemy import UUID, Column, Enum, String
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.configuration.data_product_types.enums import DataProductIconKey
from app.database.database import Base, ensure_exists
from app.shared.model import BaseORM

if TYPE_CHECKING:
    from app.data_products.model import DataProduct


class DataProductType(Base, BaseORM):
    __tablename__ = "data_product_types"
    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    name = Column(String)
    description = Column(String)
    icon_key: Mapped[DataProductIconKey | None] = mapped_column(
        Enum(DataProductIconKey), default=DataProductIconKey.DEFAULT
    )

    # Relationships
    data_products: Mapped[list["DataProduct"]] = relationship(lazy="raise")

    @property
    def data_product_count(self) -> int:
        return len(self.data_products)


def ensure_data_product_type_exists(
    data_product_type_id: uuid.UUID, db: Session, **kwargs
) -> DataProductType:
    return ensure_exists(data_product_type_id, db, DataProductType, **kwargs)
