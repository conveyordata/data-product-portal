from typing import Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import exists, func, select
from sqlalchemy.orm import Session, selectinload

from app.abstract_data_product.model import AbstractDataProduct
from app.authorization.sync import AuthorizationSync
from app.configuration.domains.model import Domain as DomainModel
from app.configuration.domains.model import ensure_domain_exists
from app.configuration.domains.schema_request import DomainCreate, DomainUpdate
from app.configuration.domains.schema_response import (
    CreateDomainResponse,
    GetDomainResponse,
    GetDomainsItem,
    UpdateDomainResponse,
)
from app.configuration.domains.status import DomainStatus
from app.core.authz import Authorization
from app.core.authz.actions import AuthorizationAction
from app.database.database import UNFILTERED
from app.resource_names.validator import NamespaceValidator


class DomainService:
    def __init__(self, db: Session):
        self.db = db
        self.namespace_validator = NamespaceValidator(DomainModel)

    def get_domains(
        self,
        *,
        user_id: UUID | None = None,
        action: AuthorizationAction | None = None,
    ) -> Sequence[GetDomainsItem]:
        if action is not None and not action.targets_domain:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"{action.name} is not a domain action",
            )
        counts: dict[UUID, int] = dict(
            self.db.execute(
                select(
                    DomainModel.id,
                    func.count(AbstractDataProduct.id),
                )
                .outerjoin(
                    AbstractDataProduct,
                    AbstractDataProduct.domain_id == DomainModel.id,
                )
                .group_by(DomainModel.id),
                execution_options=UNFILTERED,
            ).all()
        )

        domains = self.db.scalars(select(DomainModel).order_by(DomainModel.name)).all()
        if action is not None:
            authorization = Authorization(self.db)
            domains = [
                domain
                for domain in domains
                if domain.status != DomainStatus.DELETING
                and authorization.has_access(
                    sub=str(user_id), dom=str(domain.id), obj=str(domain.id), act=action
                )
            ]
        return [
            GetDomainsItem(
                id=domain.id,
                name=domain.name,
                namespace=domain.namespace,
                description=domain.description,
                status=domain.status,
                finalizers=domain.finalizers,
                abstract_data_product_count=counts.get(domain.id, 0),
            )
            for domain in domains
        ]

    def get_domain(self, id: UUID) -> GetDomainResponse:
        return ensure_domain_exists(id, self.db)

    def _ensure_not_deleting(self, domain: DomainModel) -> None:
        if domain.status == DomainStatus.DELETING:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Domain '{domain.name}' is pending deletion and cannot be used or modified",
            )

    def _get_locked(self, id: UUID, read: bool = False) -> DomainModel:
        # Serializes assignments with deletion checks until the transaction commits;
        # a read lock still blocks deletion without serializing assignments
        return ensure_domain_exists(
            id,
            self.db,
            with_for_update={"read": read},
            populate_existing=True,
        )

    def lock(self, id: UUID) -> None:
        self._get_locked(id)

    def ensure_assignable(self, id: UUID) -> None:
        self._ensure_not_deleting(self._get_locked(id, read=True))

    def create_domain(self, domain_create: DomainCreate) -> CreateDomainResponse:
        self.namespace_validator.ensure_valid(domain_create.namespace, self.db)
        domain = DomainModel(**domain_create.model_dump())
        self.db.add(domain)
        self.db.flush()
        return CreateDomainResponse(id=domain.id)

    def update_domain(self, id: UUID, domain: DomainUpdate) -> UpdateDomainResponse:
        current_domain = self._get_locked(id)
        self._ensure_not_deleting(current_domain)
        updated_domain = domain.model_dump()

        for attr, value in updated_domain.items():
            setattr(current_domain, attr, value)

        self.db.flush()
        return UpdateDomainResponse(id=id)

    def mark_for_deletion(self, id: UUID) -> bool:
        domain = self._get_locked(id)
        self._ensure_no_data_products(id)
        if not domain.finalizers:
            return True
        domain.status = DomainStatus.DELETING
        self.db.flush()
        return False

    def add_finalizer(self, id: UUID, finalizer: str) -> None:
        domain = self._get_locked(id)
        self._ensure_not_deleting(domain)
        if finalizer in domain.finalizers:
            return
        domain.finalizers = [*domain.finalizers, finalizer]
        self.db.flush()

    def remove_finalizer(self, id: UUID, finalizer: str) -> bool:
        domain = self._get_locked(id)
        if finalizer not in domain.finalizers:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Finalizer '{finalizer}' not found",
            )
        domain.finalizers = [f for f in domain.finalizers if f != finalizer]
        should_delete = domain.status == DomainStatus.DELETING and not domain.finalizers
        if should_delete and self._has_data_products(id):
            # Still in use, so cancel the deletion; provisioners reconcile it back
            domain.status = DomainStatus.ACTIVE
            should_delete = False
        self.db.flush()
        return should_delete

    def _has_data_products(self, id: UUID) -> bool:
        return bool(
            self.db.scalar(
                select(exists().where(AbstractDataProduct.domain_id == id)),
                execution_options=UNFILTERED,
            )
        )

    def _ensure_no_data_products(self, id: UUID) -> None:
        if self._has_data_products(id):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Cannot delete a domain that still has data products or explorations",
            )

    def remove_domain(self, id: UUID) -> None:
        domain = ensure_domain_exists(id, self.db)
        self.db.delete(domain)
        AuthorizationSync(self.db).invalidate(domain)

    def migrate_domain(self, from_id: UUID, to_id: UUID) -> None:
        domain = ensure_domain_exists(
            from_id,
            self.db,
            options=[
                selectinload(DomainModel.abstract_data_products),
            ],
            execution_options=UNFILTERED,
        )
        self.ensure_assignable(to_id)

        for data_product in domain.abstract_data_products:
            data_product.domain_id = to_id

        self.db.flush()
