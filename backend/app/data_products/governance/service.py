from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Final, NamedTuple
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data_products.governance.enums import (
    CheckKey,
    CheckReason,
    ResourceFinding,
    ResourceKind,
)
from app.data_products.governance.model import (
    GovernanceCheckResult,
    GovernanceEvaluation,
    GovernancePortObservation,
    GovernanceResourceReference,
)
from app.data_products.model import ensure_data_product_exists
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.output_ports.data_quality.model import (
    latest_data_quality_summary,
)
from app.data_products.output_ports.model import OutputPort
from app.data_products.output_ports.status import OutputPortStatus
from app.database.database import UNFILTERED
from app.shared.model import naive_utc_now
from app.shared.schema import ApiDateTime


class CheckDefinition(NamedTuple):
    key: CheckKey
    weight: int


ASSESSMENT_REVISION: Final = 1
ASSESSMENT_DEFINITIONS: Final = {
    1: (
        CheckDefinition(CheckKey.DESCRIPTION, 1),
        CheckDefinition(CheckKey.PUBLISHED_OUTPUT_PORT, 1),
        CheckDefinition(CheckKey.REPORTED_QUALITY, 1),
    )
}


class QualityObservation(BaseModel):
    output_port_id: UUID
    summary_id: UUID | None
    reported_at: ApiDateTime | None
    status: DataQualityStatus | None


class CheckResult(BaseModel):
    key: CheckKey
    earned_fraction: float | None
    reason: CheckReason | None = None
    observed_count: int
    eligible_count: int | None = None
    output_port_ids: list[UUID] = Field(default_factory=list)
    quality_observations: list[QualityObservation] = Field(default_factory=list)


class Assessment(BaseModel):
    data_product_id: UUID
    observed_at: ApiDateTime
    score: float
    checks: list[CheckResult]


@dataclass(frozen=True)
class AssessmentFacts:
    description: str | None
    quality_observations: list[QualityObservation]


class GovernanceCheck(ABC):
    key: CheckKey

    @abstractmethod
    def evaluate(self, facts: AssessmentFacts) -> CheckResult: ...


class DescriptionCheck(GovernanceCheck):
    key = CheckKey.DESCRIPTION

    def evaluate(self, facts: AssessmentFacts) -> CheckResult:
        has_description = bool(facts.description and facts.description.strip())
        return CheckResult(
            key=self.key,
            earned_fraction=float(has_description),
            observed_count=int(has_description),
        )


class PublishedOutputPortCheck(GovernanceCheck):
    key = CheckKey.PUBLISHED_OUTPUT_PORT

    def evaluate(self, facts: AssessmentFacts) -> CheckResult:
        port_ids = [
            observation.output_port_id for observation in facts.quality_observations
        ]
        return CheckResult(
            key=self.key,
            earned_fraction=float(bool(port_ids)),
            observed_count=len(port_ids),
            output_port_ids=port_ids,
        )


class ReportedQualityCheck(GovernanceCheck):
    key = CheckKey.REPORTED_QUALITY

    def evaluate(self, facts: AssessmentFacts) -> CheckResult:
        observations = facts.quality_observations
        passing_quality = sum(
            observation.status == DataQualityStatus.SUCCESS
            for observation in observations
        )
        return CheckResult(
            key=self.key,
            earned_fraction=passing_quality / len(observations)
            if observations
            else None,
            reason=None if observations else CheckReason.INAPPLICABLE,
            observed_count=passing_quality,
            eligible_count=len(observations),
            quality_observations=observations,
        )


class GovernanceAssessmentService:
    def __init__(self, db: Session):
        self.db = db

    def assess(self, data_product_id: UUID) -> Assessment:
        observed_at = naive_utc_now()
        product = ensure_data_product_exists(
            data_product_id, self.db, execution_options=UNFILTERED
        )
        facts = AssessmentFacts(
            description=product.description,
            quality_observations=self._quality_observations(data_product_id),
        )
        checks = [
            check.evaluate(facts)
            for check in (
                DescriptionCheck(),
                PublishedOutputPortCheck(),
                ReportedQualityCheck(),
            )
        ]
        fractions = [
            check.earned_fraction
            for check in checks
            if check.earned_fraction is not None
        ]
        return Assessment(
            data_product_id=data_product_id,
            observed_at=observed_at,
            score=100 * sum(fractions) / len(fractions),
            checks=checks,
        )

    def save(self, run_id: UUID, assessment: Assessment) -> GovernanceEvaluation:
        evaluation = GovernanceEvaluation(
            run_id=run_id,
            data_product_id=assessment.data_product_id,
            score=assessment.score,
            assessment_revision=ASSESSMENT_REVISION,
            checks=[
                GovernanceCheckResult(
                    check_key=check.key,
                    earned_fraction=check.earned_fraction,
                    reason=check.reason,
                    observed_at=assessment.observed_at,
                    observed_count=check.observed_count,
                    eligible_count=check.eligible_count,
                    observations=[
                        GovernancePortObservation(
                            output_port_id=observation.output_port_id,
                            summary_id=observation.summary_id,
                            reported_at=observation.reported_at,
                            overall_status=observation.status,
                        )
                        for observation in check.quality_observations
                    ],
                    references=[
                        GovernanceResourceReference(
                            kind=ResourceKind.OUTPUT_PORT,
                            resource_id=port_id,
                            finding=ResourceFinding.SCOPE,
                        )
                        for port_id in (
                            check.output_port_ids
                            if check.key == CheckKey.PUBLISHED_OUTPUT_PORT
                            else [
                                observation.output_port_id
                                for observation in check.quality_observations
                            ]
                        )
                    ],
                )
                for check in assessment.checks
            ],
        )
        self.db.add(evaluation)
        self.db.flush()
        return evaluation

    def _quality_observations(self, data_product_id: UUID) -> list[QualityObservation]:
        latest = latest_data_quality_summary()
        rows: Sequence[tuple[UUID, UUID | None, datetime | None, str | None]] = (
            self.db.execute(
                select(
                    OutputPort.id, latest.id, latest.created_at, latest.overall_status
                )
                .outerjoin(latest, latest.output_port_id == OutputPort.id)
                .where(
                    OutputPort.data_product_id == data_product_id,
                    OutputPort.status == OutputPortStatus.ACTIVE,
                )
                .order_by(OutputPort.id)
                .execution_options(**UNFILTERED)
            )
            .tuples()
            .all()
        )
        return [
            QualityObservation(
                output_port_id=port_id,
                summary_id=summary_id,
                reported_at=reported_at,
                status=quality_status,
            )
            for port_id, summary_id, reported_at, quality_status in rows
        ]
