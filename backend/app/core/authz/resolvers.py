from dataclasses import dataclass
from typing import ClassVar, Optional
from uuid import UUID

from fastapi import Request
from fastapi.exceptions import RequestValidationError
from pydantic import TypeAdapter, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import InstrumentedAttribute, Session

from app.abstract_data_product.model import AbstractDataProduct
from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.domain.model import DomainRoleAssignment
from app.authorization.role_assignments.output_port.model import (
    DatasetRoleAssignment,
)
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProduct
from app.data_products.output_ports.model import OutputPort


@dataclass(frozen=True)
class AuthorizationContext:
    object_id: str
    parent_id: str
    domain_id: str


class SubjectResolver:
    DEFAULT: str = "*"
    _UUID: ClassVar[TypeAdapter[UUID]] = TypeAdapter(UUID)

    @classmethod
    def context(cls, db: Session, id_: UUID | None) -> AuthorizationContext:
        """The object `id_`, its parent and its Domain, each the wildcard when it has none."""
        parent_id, domain_id = (
            (None, None) if id_ is None else cls._parent_and_domain(db, id_)
        )
        return AuthorizationContext(
            object_id=cls._or_wildcard(id_),
            parent_id=cls._or_wildcard(parent_id),
            domain_id=cls._or_wildcard(domain_id),
        )

    @classmethod
    async def resolve_id(cls, request: Request, key: str, db: Session) -> UUID | None:
        value, location = await cls._read(request, key)
        if value is None:
            return None
        try:
            return cls._UUID.validate_python(value)
        except ValidationError as error:
            raise RequestValidationError(
                [
                    {**e, "loc": (location, key, *e["loc"])}
                    for e in error.errors(include_url=False)
                ]
            ) from None

    @staticmethod
    async def _read(request: Request, key: str) -> tuple[object, Optional[str]]:
        """The value the endpoint declares under `key`, and where: path, query or body."""
        dependant = request.scope["route"].dependant
        if any(p.name == key for p in dependant.path_params):
            return request.path_params.get(key), "path"
        if any(p.name == key for p in dependant.query_params):
            return request.query_params.get(key), "query"
        if dependant.body_params:
            try:
                json_body = await request.json()
            except ValueError:
                return None, "body"
            return (json_body.get(key) if isinstance(json_body, dict) else None), "body"
        return None, None

    @classmethod
    def _parent_and_domain(
        cls, db: Session, id_: UUID
    ) -> tuple[UUID | None, UUID | None]:
        return None, None

    @classmethod
    def _or_wildcard(cls, id_: UUID | None) -> str:
        return cls.DEFAULT if id_ is None else str(id_)


class EmptyResolver(SubjectResolver):
    @classmethod
    async def resolve_id(cls, request: Request, key: str, db: Session) -> UUID | None:
        return None


class DataProductResolver(SubjectResolver):
    @classmethod
    def _parent_and_domain(
        cls, db: Session, id_: UUID
    ) -> tuple[UUID | None, UUID | None]:
        return None, db.scalar(
            select(AbstractDataProduct.domain_id).where(AbstractDataProduct.id == id_)
        )


class DomainResolver(SubjectResolver):
    @classmethod
    def _parent_and_domain(
        cls, db: Session, id_: UUID
    ) -> tuple[UUID | None, UUID | None]:
        return None, id_


class OutputPortResolver(SubjectResolver):
    @classmethod
    def _parent_and_domain(
        cls, db: Session, id_: UUID
    ) -> tuple[UUID | None, UUID | None]:
        row = db.execute(
            select(OutputPort.data_product_id, DataProduct.domain_id)
            .join(DataProduct, OutputPort.data_product_id == DataProduct.id)
            .where(OutputPort.id == id_)
        ).one_or_none()
        return (None, None) if row is None else (row.data_product_id, row.domain_id)


def resolver_for(action: AuthorizationAction) -> type[SubjectResolver]:
    """The resolver of the kind of resource that `action` acts on."""
    if action.targets_domain:
        return DomainResolver
    if action.targets_output_port:
        return OutputPortResolver
    if action.targets_data_product:
        return DataProductResolver
    return EmptyResolver


class _ReferenceResolver(SubjectResolver):
    refers_to: ClassVar[InstrumentedAttribute]

    @classmethod
    async def resolve_id(cls, request: Request, key: str, db: Session) -> UUID | None:
        id_ = await super().resolve_id(request, key, db)
        if id_ is None:
            return None
        model = cls.refers_to.class_
        return db.scalar(select(cls.refers_to).where(model.id == id_))


class DataProductRoleAssignmentResolver(_ReferenceResolver, DataProductResolver):
    refers_to = DataProductRoleAssignment.data_product_id


class OutputPortRoleAssignmentResolver(_ReferenceResolver, OutputPortResolver):
    refers_to = DatasetRoleAssignment.output_port_id


class DomainRoleAssignmentResolver(_ReferenceResolver, DomainResolver):
    refers_to = DomainRoleAssignment.domain_id


class DataProductNameResolver(DataProductResolver):
    @classmethod
    async def resolve_id(cls, request: Request, key: str, db: Session) -> UUID | None:
        namespace, _ = await cls._read(request, key)
        if not isinstance(namespace, str):
            return None
        return db.execute(
            select(DataProduct.id).where(DataProduct.namespace == namespace)
        ).scalar_one_or_none()
