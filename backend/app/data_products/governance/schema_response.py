from uuid import UUID

from pydantic import BaseModel

from app.shared.schema import ApiDateTime


class GovernanceQualityObservation(BaseModel):
    output_port_id: UUID
    summary_id: UUID | None
    reported_at: ApiDateTime | None
    overall_status: str | None


class GovernanceCheckResponse(BaseModel):
    key: str
    redacted: bool
    earned_fraction: float | None = None
    reason: str | None = None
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
