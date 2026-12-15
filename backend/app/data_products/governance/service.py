from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.data_products.governance.enums import CheckKey, CheckReason
from app.data_products.model import ensure_data_product_exists
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.output_ports.data_quality.model import (
    latest_data_quality_summary,
)
from app.data_products.output_ports.model import OutputPort
from app.data_products.output_ports.status import OutputPortStatus
from app.database.database import UNFILTERED
from app.shared.schema import ApiDateTime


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
    score: float
    checks: list[CheckResult]


class GovernanceAssessmentService:
    def __init__(self, db: Session):
        self.db = db

    def assess(self, data_product_id: UUID) -> Assessment:
        product = ensure_data_product_exists(
            data_product_id, self.db, execution_options=UNFILTERED
        )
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
        observations = [
            QualityObservation(
                output_port_id=port_id,
                summary_id=summary_id,
                reported_at=reported_at,
                status=quality_status,
            )
            for port_id, summary_id, reported_at, quality_status in rows
        ]
        port_ids = [observation.output_port_id for observation in observations]
        passing_quality = sum(
            observation.status == DataQualityStatus.SUCCESS
            for observation in observations
        )
        has_description = bool(product.description and product.description.strip())
        checks = [
            CheckResult(
                key=CheckKey.DESCRIPTION,
                earned_fraction=float(has_description),
                observed_count=int(has_description),
            ),
            CheckResult(
                key=CheckKey.PUBLISHED_OUTPUT_PORT,
                earned_fraction=float(bool(port_ids)),
                observed_count=len(port_ids),
                output_port_ids=port_ids,
            ),
            CheckResult(
                key=CheckKey.REPORTED_QUALITY,
                earned_fraction=passing_quality / len(port_ids) if port_ids else None,
                reason=None if port_ids else CheckReason.INAPPLICABLE,
                observed_count=passing_quality,
                eligible_count=len(port_ids),
                quality_observations=observations,
            ),
        ]
        fractions = [
            check.earned_fraction
            for check in checks
            if check.earned_fraction is not None
        ]
        return Assessment(
            data_product_id=data_product_id,
            score=100 * sum(fractions) / len(fractions),
            checks=checks,
        )
