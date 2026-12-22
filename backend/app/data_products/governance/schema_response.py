from uuid import UUID

from pydantic import BaseModel

from app.data_products.governance.enums import CheckKey, CheckReason
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.shared.schema import ApiDateTime


class GovernanceQualityObservation(BaseModel):
    output_port_id: UUID
    summary_id: UUID | None
    reported_at: ApiDateTime | None
    overall_status: DataQualityStatus | None


class GovernanceCheckResponse(BaseModel):
    key: CheckKey
    redacted: bool
    earned_fraction: float | None = None
    reason: CheckReason | None = None
    observed_at: ApiDateTime | None = None
    observed_count: int | None = None
    eligible_count: int | None = None
    output_port_ids: list[UUID] | None = None
    quality_observations: list[GovernanceQualityObservation] | None = None


class GovernanceAssessmentResponse(BaseModel):
    evaluated_at: ApiDateTime
    score: float | None
    assessment_revision: int
    checks: list[GovernanceCheckResponse]


class GovernanceCurrentResponse(BaseModel):
    assessment: GovernanceAssessmentResponse | None
    stale: bool
    last_failure_at: ApiDateTime | None
    interrupted: bool


class GovernanceHistoryResponse(BaseModel):
    assessments: list[GovernanceAssessmentResponse]
