from dataclasses import dataclass
from typing import ClassVar, Type, TypeAlias, Union
from uuid import UUID

from fastapi import Request
from sqlalchemy import select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.domain.model import DomainRoleAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.data_products.model import DataProduct
from app.data_products.output_ports.model import OutputPort
from app.data_products.technical_assets.model import TechnicalAsset
from app.explorations.model import Exploration

Model: TypeAlias = Union[
    Type[DataProduct], Type[OutputPort], Type[TechnicalAsset], Type[Exploration], None
]


@dataclass(frozen=True)
class AuthorizationContext:
    object_id: str
    parent_id: str
    domain_id: str


class SubjectResolver:
    DEFAULT: str = "*"
    model: Model = None

    @classmethod
    async def _resolve(
        cls,
        request: Request,
        key: str,
        db: Session,
    ):
        dependant = request.scope["route"].dependant
        value = None
        if any(p.name == key for p in dependant.path_params):
            value = request.path_params.get(key)
        elif any(p.name == key for p in dependant.query_params):
            value = request.query_params.get(key)
        elif dependant.body_params:
            try:
                json_body = await request.json()
            except ValueError:
                json_body = None
            if isinstance(json_body, dict):
                value = json_body.get(key)
        return value if isinstance(value, str) else cls.DEFAULT

    @classmethod
    async def _resolve_domain(
        cls,
        db: Session,
        id_: str,
    ) -> str:
        if id_ == cls.DEFAULT or cls.model is None:
            return cls.DEFAULT
        domain = db.scalar(select(cls.model.domain_id).where(cls.model.id == id_))
        return cls.DEFAULT if domain is None else str(domain)

    @classmethod
    async def _resolve_parent(cls, db: Session, id_: str) -> str:
        return cls.DEFAULT

    @classmethod
    async def resolve_context(
        cls,
        request: Request,
        key: str,
        db: Session,
    ) -> AuthorizationContext:
        object_id = _canonical(str(await cls._resolve(request, key, db)))
        return AuthorizationContext(
            object_id=object_id,
            parent_id=await cls._resolve_parent(db, object_id),
            domain_id=await cls._resolve_domain(db, object_id),
        )


def _canonical(id_: str) -> str:
    try:
        return str(UUID(id_))
    except ValueError:
        return id_


class EmptyResolver(SubjectResolver):
    @classmethod
    async def _resolve(
        cls,
        request: Request,
        key: str,
        db: Session,
    ):
        return cls.DEFAULT


class DataProductResolver(SubjectResolver):
    model: Model = DataProduct


class ExplorationResolver(SubjectResolver):
    model: Model = Exploration


class DomainResolver(SubjectResolver):
    @classmethod
    async def _resolve_domain(cls, db: Session, id_: str) -> str:
        return id_


class OutputPortResolver(SubjectResolver):
    model: Model = OutputPort

    @classmethod
    async def _resolve_domain(
        cls,
        db: Session,
        id_: str,
    ) -> str:
        if id_ == cls.DEFAULT or cls.model is None:
            return cls.DEFAULT
        domain = db.scalar(
            select(DataProduct.domain_id).join(cls.model).where(cls.model.id == id_)
        )
        return cls.DEFAULT if domain is None else str(domain)

    @classmethod
    async def _resolve_parent(cls, db: Session, id_: str) -> str:
        return output_port_parent(db, id_)


def output_port_parent(db: Session, id_: str) -> str:
    """The Data Product owning Output Port `id_`, or the wildcard when `id_` is no Output Port."""
    if id_ == SubjectResolver.DEFAULT:
        return SubjectResolver.DEFAULT
    data_product_id = db.scalar(
        select(OutputPort.data_product_id).where(OutputPort.id == id_)
    )
    return SubjectResolver.DEFAULT if data_product_id is None else str(data_product_id)


class _ReferenceResolver(SubjectResolver):
    """Resolves a row's id to the value of its column `refers_to`."""

    refers_to: ClassVar[InstrumentedAttribute]

    @classmethod
    async def _resolve(cls, request: Request, key: str, db: Session):
        obj = await super()._resolve(request, key, db)
        try:
            id_ = UUID(obj)
        except ValueError:
            return cls.DEFAULT
        model = cls.refers_to.class_
        resolved = db.scalar(select(cls.refers_to).where(model.id == id_))
        return cls.DEFAULT if resolved is None else resolved


class DataProductRoleAssignmentResolver(_ReferenceResolver, DataProductResolver):
    refers_to = DataProductRoleAssignment.data_product_id


class OutputPortRoleAssignmentResolver(_ReferenceResolver, OutputPortResolver):
    refers_to = DatasetRoleAssignment.output_port_id


class DomainRoleAssignmentResolver(_ReferenceResolver, DomainResolver):
    refers_to = DomainRoleAssignment.domain_id


class DataProductNameResolver(SubjectResolver):
    model: Model = DataProduct

    @classmethod
    async def _resolve(
        cls,
        request: Request,
        key: str,
        db: Session,
    ):
        obj = await DataProductResolver._resolve(request, key, db)
        if obj != cls.DEFAULT:
            data_product = (
                db.scalars(select(DataProduct).where(DataProduct.namespace == obj))
                .unique()
                .one_or_none()
            )
            if data_product:
                return data_product.id
        return cls.DEFAULT
