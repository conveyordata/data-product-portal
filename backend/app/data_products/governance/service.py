import re
from abc import ABC, abstractmethod
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime, time
from typing import Final
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import Select, select
from sqlalchemy.orm import Session, selectinload

from app.data_products.governance.enums import (
    CheckKey,
    CheckReason,
    ResourceKind,
)
from app.data_products.governance.model import (
    GovernanceCheckResult,
    GovernanceEvaluation,
    GovernanceEvaluationFailure,
    GovernanceOutputPortObservation,
    GovernanceResourceReference,
    GovernanceRun,
)
from app.data_products.governance.schema_response import (
    GovernanceAssessmentResponse,
    GovernanceCheckResponse,
    GovernanceCurrentResponse,
    GovernanceHistoryResponse,
    GovernanceQualityObservation,
)
from app.data_products.model import ensure_data_product_exists
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.output_ports.data_quality.model import (
    latest_data_quality_summary,
)
from app.data_products.output_ports.model import OutputPort
from app.data_products.output_ports.status import OutputPortStatus
from app.database.database import UNFILTERED
from app.shared.model import naive_utc_now, utc_today
from app.shared.schema import ApiDateTime

ASSESSMENT_REVISION: Final = 2
ASSESSMENT_DEFINITIONS: Final = {
    1: {
        CheckKey.DESCRIPTION: 1,
        CheckKey.PUBLISHED_OUTPUT_PORT: 1,
        CheckKey.REPORTED_QUALITY: 1,
    },
    2: {
        CheckKey.DESCRIPTION: 1,
        CheckKey.ABOUT: 1,
        CheckKey.PUBLISHED_OUTPUT_PORT: 1,
        CheckKey.REPORTED_QUALITY: 1,
    },
}
HTML_TAG: Final = re.compile(r"<[^>]*>")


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
    about: str | None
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


class AboutCheck(GovernanceCheck):
    key = CheckKey.ABOUT

    def evaluate(self, facts: AssessmentFacts) -> CheckResult:
        has_about = bool(
            facts.about and HTML_TAG.sub("", facts.about).replace("&nbsp;", " ").strip()
        )
        return CheckResult(
            key=self.key,
            earned_fraction=float(has_about),
            observed_count=int(has_about),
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
            about=product.about,
            quality_observations=self._quality_observations(data_product_id),
        )
        checks = [
            check.evaluate(facts)
            for check in (
                DescriptionCheck(),
                AboutCheck(),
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
                        GovernanceOutputPortObservation(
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

    def latest_assessment(self, data_product_id: UUID) -> GovernanceCurrentResponse:
        product = ensure_data_product_exists(data_product_id, self.db)
        evaluation = self.db.scalar(
            self._evaluations(data_product_id)
            .order_by(
                GovernanceEvaluation.evaluated_at.desc(), GovernanceEvaluation.id.desc()
            )
            .limit(1)
        )
        failure = self.db.scalar(
            select(GovernanceEvaluationFailure)
            .where(GovernanceEvaluationFailure.data_product_id == data_product_id)
            .order_by(
                GovernanceEvaluationFailure.failed_at.desc(),
                GovernanceEvaluationFailure.run_id.desc(),
            )
            .limit(1)
        )
        failure_at = (
            failure.failed_at
            if failure
            and (not evaluation or failure.failed_at > evaluation.evaluated_at)
            else None
        )
        interrupted_runs = select(GovernanceRun.id).where(
            GovernanceRun.status == "interrupted"
        )
        if evaluation:
            interrupted_runs = interrupted_runs.where(
                GovernanceRun.started_at > evaluation.evaluated_at
            )
        elif product.created_on:
            interrupted_runs = interrupted_runs.where(
                GovernanceRun.started_at >= product.created_on
            )
        interrupted = bool(self.db.scalar(interrupted_runs.limit(1)))
        assessment = self._serialize([evaluation])[0] if evaluation else None
        return GovernanceCurrentResponse(
            assessment=assessment,
            stale=bool(failure_at or interrupted),
            last_failure_at=failure_at,
            interrupted=interrupted,
        )

    def history(
        self, data_product_id: UUID, since: date | None, until: date | None
    ) -> GovernanceHistoryResponse:
        ensure_data_product_exists(data_product_id, self.db)
        if since is None:
            since = date.fromordinal(max(1, (until or utc_today()).toordinal() - 180))
        if until is not None and until < since:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="until must not be before since",
            )
        query = self._evaluations(data_product_id).where(
            GovernanceEvaluation.evaluated_at >= datetime.combine(since, time.min)
        )
        if until is not None:
            query = query.where(
                GovernanceEvaluation.evaluated_at <= datetime.combine(until, time.max)
            )
        evaluations = self.db.scalars(
            query.order_by(
                GovernanceEvaluation.evaluated_at.desc(), GovernanceEvaluation.id.desc()
            )
        ).all()
        return GovernanceHistoryResponse(assessments=self._serialize(evaluations))

    def _evaluations(self, data_product_id: UUID) -> Select[GovernanceEvaluation]:
        return (
            select(GovernanceEvaluation)
            .where(GovernanceEvaluation.data_product_id == data_product_id)
            .options(
                selectinload(GovernanceEvaluation.checks).selectinload(
                    GovernanceCheckResult.references
                ),
                selectinload(GovernanceEvaluation.checks).selectinload(
                    GovernanceCheckResult.observations
                ),
            )
        )

    def _serialize(
        self, evaluations: Sequence[GovernanceEvaluation]
    ) -> list[GovernanceAssessmentResponse]:
        output_port_ids = {
            reference.resource_id
            for evaluation in evaluations
            for check in evaluation.checks
            for reference in check.references
            if reference.kind == ResourceKind.OUTPUT_PORT
        }
        visible_ids = set(
            self.db.scalars(
                select(OutputPort.id).where(OutputPort.id.in_(output_port_ids))
            )
        )
        return [
            GovernanceAssessmentResponse(
                evaluated_at=evaluation.evaluated_at,
                score=evaluation.score,
                assessment_revision=evaluation.assessment_revision,
                checks=[
                    self._check(check, visible_ids)
                    for check in sorted(
                        evaluation.checks, key=lambda item: item.check_key
                    )
                ],
            )
            for evaluation in evaluations
        ]

    def _check(
        self, check: GovernanceCheckResult, visible_ids: set[UUID]
    ) -> GovernanceCheckResponse:
        references = {
            reference.resource_id
            for reference in check.references
            if reference.kind == ResourceKind.OUTPUT_PORT
        }
        if (
            any(
                reference.kind != ResourceKind.OUTPUT_PORT
                for reference in check.references
            )
            or not references.issubset(visible_ids)
            or any(
                observation.output_port_id not in references
                for observation in check.observations
            )
        ):
            return GovernanceCheckResponse(key=check.check_key, redacted=True)
        return GovernanceCheckResponse(
            key=check.check_key,
            redacted=False,
            earned_fraction=check.earned_fraction,
            reason=check.reason,
            observed_at=check.observed_at,
            observed_count=check.observed_count,
            eligible_count=check.eligible_count,
            output_port_ids=sorted(references),
            quality_observations=[
                GovernanceQualityObservation(
                    output_port_id=observation.output_port_id,
                    summary_id=observation.summary_id,
                    reported_at=observation.reported_at,
                    overall_status=observation.overall_status,
                )
                for observation in sorted(
                    check.observations, key=lambda item: item.output_port_id
                )
            ],
        )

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
