import uuid
from typing import TYPE_CHECKING, Any, Sequence

from sqlalchemy import UUID, CheckConstraint, String, UniqueConstraint
from sqlalchemy.ext.associationproxy import AssociationProxy, association_proxy
from sqlalchemy.orm import Mapped, Session, mapped_column, relationship

from app.database.database import Base, ensure_exists
from app.shared.model import BaseORM

# Added for type checking in the IDE, disabled at runtime to avoid circular dependencies
if TYPE_CHECKING:
    from app.abstract_data_product.input_ports.model import InputPort
    from app.authorization.role_assignments.data_product.model import (
        DataProductRoleAssignment,
    )
    from app.authorization.role_assignments.domain.model import DomainRoleAssignment
    from app.authorization.role_assignments.global_.model import (
        GlobalRoleAssignment,
    )
    from app.data_products.model import DataProduct


class Identity(Base, BaseORM):
    __tablename__ = "identities"
    __table_args__ = (
        CheckConstraint(
            "type IN ('user', 'group', 'machine_user')",
            name="ck_identities_type",
        ),
        UniqueConstraint(
            "type",
            "external_id",
            name="uq_identities_type_external_id",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    type: Mapped[str] = mapped_column(String, nullable=False)
    external_id: Mapped[str] = mapped_column(String, nullable=False)

    data_product_roles: Mapped[list["DataProductRoleAssignment"]] = relationship(
        foreign_keys="DataProductRoleAssignment.identity_id",
        back_populates="identity",
        cascade="all, delete-orphan",
        lazy="raise",
    )
    data_products: AssociationProxy[list["DataProduct"]] = association_proxy(
        "data_product_roles",
        "data_product",
    )

    domain_roles: Mapped[list["DomainRoleAssignment"]] = relationship(
        foreign_keys="DomainRoleAssignment.identity_id",
        back_populates="identity",
        cascade="all, delete-orphan",
        lazy="raise",
    )

    input_ports: Mapped[list["InputPort"]] = relationship(
        back_populates="consuming_identity",
        cascade="all, delete-orphan",
        lazy="raise",
    )

    global_role: Mapped["GlobalRoleAssignment"] = relationship(
        foreign_keys="GlobalRoleAssignment.identity_id",
        back_populates="identity",
        cascade="all, delete-orphan",
        lazy="select",
    )

    __mapper_args__ = {
        "polymorphic_on": type,
        "polymorphic_abstract": True,
    }


def ensure_identity_exists(
    identity_id: uuid.UUID, db: Session, options: Sequence[Any] = ()
) -> Identity:
    return ensure_exists(identity_id, db, Identity, options=options)
