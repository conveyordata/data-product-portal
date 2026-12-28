import uuid

from sqlalchemy import UUID, ForeignKey, String, func, select
from sqlalchemy import Enum as SAEnum
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.orm import Mapped, Session, deferred, mapped_column, relationship

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.input_ports.model import InputPort
from app.abstract_data_product.type import AbstractDataProductType
from app.configuration.domains.model import Domain
from app.data_products.status import AbstractDataProductStatus
from app.database.database import Base, ensure_exists
from app.shared.model import BaseORM


class AbstractDataProduct(Base, BaseORM):
    __tablename__ = "abstract_data_products"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String)
    namespace: Mapped[str] = mapped_column(String)

    __mapper_args__ = {
        "polymorphic_identity": AbstractDataProductType.UNKNOWN,
        "polymorphic_on": "abstract_data_product_type",
    }
    abstract_data_product_type: Mapped[AbstractDataProductType] = mapped_column(
        SAEnum(
            AbstractDataProductType,
            values_callable=lambda enum: [e.value for e in enum],
            native_enum=False,  # keep as string/varchar in DB
            validate_strings=True,
        ),
        nullable=False,
    )

    status: Mapped[AbstractDataProductStatus] = mapped_column(
        SAEnum(
            AbstractDataProductStatus,
            values_callable=lambda enum: [e.value for e in enum],
            native_enum=False,
            validate_strings=True,
        ),
        nullable=False,
        default=AbstractDataProductStatus.ACTIVE,
        server_default=AbstractDataProductStatus.ACTIVE.value,
    )

    description: Mapped[str | None] = mapped_column(String)
    domain_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("domains.id"))
    domain: Mapped[Domain] = relationship(
        back_populates="abstract_data_products", lazy="joined"
    )
    input_ports: Mapped[list["InputPort"]] = relationship(
        back_populates="consuming_abstract_data_product",
        cascade="all, delete-orphan",
        order_by="InputPort.status.desc()",
        lazy="raise",
    )
    input_port_count = deferred(
        select(func.count(InputPort.id))
        .where(InputPort.consuming_abstract_data_product_id == id)
        .where(InputPort.status == InputPortStatus.APPROVED)
        .correlate_except(InputPort)
        .scalar_subquery(),
        raiseload=True,
    )
    finalizers: Mapped[list[str]] = mapped_column(
        ARRAY(String), nullable=False, default=list, server_default="{}"
    )


def ensure_abstract_data_product_exists(
    id: uuid.UUID, db: Session, **kwargs
) -> "AbstractDataProduct":
    return ensure_exists(id, db, AbstractDataProduct, **kwargs)
