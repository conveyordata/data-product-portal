from datetime import date
from uuid import UUID

from fastapi import APIRouter, Depends

from app.core.authz import Action, Authorization, DataProductResolver
from app.data_products.governance.schema_response import (
    GovernanceCurrentResponse,
    GovernanceHistoryResponse,
)
from app.data_products.governance.service import GovernanceAssessmentService
from app.database.deps import DbSession

router = APIRouter(
    prefix="/v2/data_products/{id}/computational_governance",
    tags=["Data Products"],
    dependencies=[
        Depends(
            Authorization.enforce(
                Action.HIDDEN__DATA_PRODUCT__READ, DataProductResolver
            )
        )
    ],
)


@router.get("", response_model_exclude_unset=True)
def get_governance(id: UUID, db: DbSession) -> GovernanceCurrentResponse:
    return GovernanceAssessmentService(db).latest_assessment(id)


@router.get("/history", response_model_exclude_unset=True)
def get_governance_history(
    id: UUID, db: DbSession, since: date | None = None, until: date | None = None
) -> GovernanceHistoryResponse:
    return GovernanceAssessmentService(db).history(id, since, until)
