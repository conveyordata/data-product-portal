from uuid import UUID

from fastapi import Request
from sqlalchemy.orm import Session

from app.abstract_data_product.service import AbstractDataProductService
from app.core.authz import DataProductResolver
from app.core.authz.authorization import Check, Enforcement


class PendingRequester(Enforcement):
    async def allows(self, request: Request, sub: str, db: Session) -> bool:
        consumer_id = await DataProductResolver.resolve_id(request, "id", db)
        output_port_id = await DataProductResolver.resolve_id(
            request, "output_port_id", db
        )
        return (
            consumer_id is not None
            and output_port_id is not None
            and AbstractDataProductService(db).is_pending_requester(
                consumer_id, output_port_id, UUID(sub)
            )
        )

    def checks(self) -> tuple[Check, ...]:
        return ()
