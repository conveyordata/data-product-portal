from math import isclose
from typing import Final, NamedTuple
from uuid import UUID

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
from app.data_products.governance.service import Assessment
from app.data_products.output_ports.data_quality.enums import DataQualityStatus


class CheckDefinition(NamedTuple):
    key: CheckKey
    title: str
    description: str
    weight: int


ASSESSMENT_REVISION: Final = 1
ASSESSMENT_DEFINITIONS: Final = {
    1: (
        CheckDefinition(
            CheckKey.DESCRIPTION, "Description", "A description is present.", 1
        ),
        CheckDefinition(
            CheckKey.PUBLISHED_OUTPUT_PORT,
            "Published Output Port",
            "At least one Output Port is active.",
            1,
        ),
        CheckDefinition(
            CheckKey.REPORTED_QUALITY,
            "Reported quality",
            "The fraction of active Output Ports with successful quality reports.",
            1,
        ),
    )
}


class GovernancePersistenceService:
    def __init__(self, db: Session):
        self.db = db

    def save(self, run_id: UUID, assessment: Assessment) -> GovernanceEvaluation:
        self._validate(assessment)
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

    @staticmethod
    def _validate(assessment: Assessment) -> None:
        checks = {check.key: check for check in assessment.checks}
        definitions = ASSESSMENT_DEFINITIONS[ASSESSMENT_REVISION]
        if len(checks) != len(assessment.checks) or set(checks) != {
            definition.key for definition in definitions
        }:
            raise ValueError("Assessment does not contain exactly the expected checks")

        description = checks[CheckKey.DESCRIPTION]
        published = checks[CheckKey.PUBLISHED_OUTPUT_PORT]
        quality = checks[CheckKey.REPORTED_QUALITY]
        port_ids = set(published.output_port_ids)
        observation_ids = [item.output_port_id for item in quality.quality_observations]
        passing = sum(
            item.status == DataQualityStatus.SUCCESS
            for item in quality.quality_observations
        )
        invalid_report = any(
            (item.summary_id is None, item.reported_at is None, item.status is None)
            not in ((True, True, True), (False, False, False))
            for item in quality.quality_observations
        )
        if (
            description.observed_count not in (0, 1)
            or description.earned_fraction != description.observed_count
            or description.reason is not None
            or description.eligible_count is not None
            or description.output_port_ids
            or description.quality_observations
            or len(port_ids) != len(published.output_port_ids)
            or published.observed_count != len(port_ids)
            or published.earned_fraction != float(bool(port_ids))
            or published.reason is not None
            or published.eligible_count is not None
            or published.quality_observations
            or len(observation_ids) != len(set(observation_ids))
            or set(observation_ids) != port_ids
            or quality.output_port_ids
            or quality.eligible_count != len(port_ids)
            or quality.observed_count != passing
            or invalid_report
            or quality.reason != (None if port_ids else CheckReason.INAPPLICABLE)
            or quality.earned_fraction
            != (passing / len(port_ids) if port_ids else None)
        ):
            raise ValueError("Assessment evidence contradicts its check results")
        weighted_fractions = [
            (checks[definition.key].earned_fraction, definition.weight)
            for definition in definitions
            if checks[definition.key].earned_fraction is not None
        ]
        score = (
            100
            * sum(
                fraction * weight
                for fraction, weight in weighted_fractions
                if fraction is not None
            )
            / sum(weight for _, weight in weighted_fractions)
        )
        if not isclose(assessment.score, score, abs_tol=1e-9):
            raise ValueError("Assessment score contradicts its check results")
