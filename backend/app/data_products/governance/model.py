from datetime import date, datetime
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    Date,
    ForeignKey,
    ForeignKeyConstraint,
    String,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.database import Base
from app.shared.model import UTCDateTime, utcnow


class GovernanceRun(Base):
    __tablename__ = "governance_runs"
    __table_args__ = (
        UniqueConstraint("scheduled_for", name="governance_run_schedule"),
        CheckConstraint(
            "status IN ('running', 'completed', 'interrupted')",
            name="governance_run_status",
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    started_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=utcnow())
    scheduled_for: Mapped[date | None] = mapped_column(Date)
    completed_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    status: Mapped[str] = mapped_column(String, default="completed", nullable=False)


class GovernanceEvaluationFailure(Base):
    __tablename__ = "governance_evaluation_failures"

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_runs.id"), primary_key=True
    )
    data_product_id: Mapped[UUID] = mapped_column(
        ForeignKey("data_products.id", ondelete="CASCADE"), primary_key=True
    )
    failed_at: Mapped[datetime] = mapped_column(UTCDateTime(), server_default=utcnow())
    error_type: Mapped[str] = mapped_column(String, nullable=False)


class GovernanceEvaluation(Base):
    __tablename__ = "governance_evaluations"
    __table_args__ = (
        UniqueConstraint("run_id", "data_product_id", name="governance_run_product"),
        CheckConstraint("score >= 0 AND score <= 100", name="governance_score_range"),
        CheckConstraint("assessment_revision > 0", name="governance_revision_positive"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_runs.id"), nullable=False
    )
    data_product_id: Mapped[UUID] = mapped_column(
        ForeignKey("data_products.id", ondelete="CASCADE"), nullable=False
    )
    evaluated_at: Mapped[datetime] = mapped_column(
        UTCDateTime(), server_default=utcnow()
    )
    score: Mapped[float] = mapped_column(nullable=False)
    assessment_revision: Mapped[int] = mapped_column(nullable=False)
    checks: Mapped[list["GovernanceCheckResult"]] = relationship(
        cascade="all, delete-orphan", lazy="raise"
    )


class GovernanceCheckResult(Base):
    __tablename__ = "governance_check_results"
    __table_args__ = (
        CheckConstraint(
            "earned_fraction IS NULL OR (earned_fraction >= 0 AND earned_fraction <= 1)",
            name="governance_fraction_range",
        ),
        CheckConstraint(
            "(earned_fraction IS NULL) = (reason IS NOT NULL)",
            name="governance_fraction_reason",
        ),
        CheckConstraint(
            "observed_count >= 0 AND (eligible_count IS NULL OR "
            "(eligible_count >= 0 AND observed_count <= eligible_count))",
            name="governance_counts_range",
        ),
    )

    evaluation_id: Mapped[UUID] = mapped_column(
        ForeignKey("governance_evaluations.id", ondelete="CASCADE"), primary_key=True
    )
    check_key: Mapped[str] = mapped_column(String, primary_key=True)
    earned_fraction: Mapped[float | None] = mapped_column()
    reason: Mapped[str | None] = mapped_column(String)
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime(), nullable=False)
    observed_count: Mapped[int] = mapped_column(nullable=False)
    eligible_count: Mapped[int | None] = mapped_column()
    observations: Mapped[list["GovernancePortObservation"]] = relationship(
        cascade="all, delete-orphan", lazy="raise"
    )
    references: Mapped[list["GovernanceResourceReference"]] = relationship(
        cascade="all, delete-orphan", lazy="raise"
    )


class GovernancePortObservation(Base):
    __tablename__ = "governance_port_observations"
    __table_args__ = (
        ForeignKeyConstraint(
            ["evaluation_id", "check_key"],
            [
                "governance_check_results.evaluation_id",
                "governance_check_results.check_key",
            ],
            ondelete="CASCADE",
        ),
        CheckConstraint(
            "(summary_id IS NULL AND reported_at IS NULL AND overall_status IS NULL) OR "
            "(summary_id IS NOT NULL AND reported_at IS NOT NULL AND overall_status IS NOT NULL)",
            name="governance_report_snapshot_complete",
        ),
    )

    evaluation_id: Mapped[UUID] = mapped_column(primary_key=True)
    check_key: Mapped[str] = mapped_column(String, primary_key=True)
    output_port_id: Mapped[UUID] = mapped_column(primary_key=True)
    summary_id: Mapped[UUID | None] = mapped_column()
    reported_at: Mapped[datetime | None] = mapped_column(UTCDateTime())
    overall_status: Mapped[str | None] = mapped_column(String)


class GovernanceResourceReference(Base):
    __tablename__ = "governance_resource_references"
    __table_args__ = (
        ForeignKeyConstraint(
            ["evaluation_id", "check_key"],
            [
                "governance_check_results.evaluation_id",
                "governance_check_results.check_key",
            ],
            ondelete="CASCADE",
        ),
    )

    evaluation_id: Mapped[UUID] = mapped_column(primary_key=True)
    check_key: Mapped[str] = mapped_column(String, primary_key=True)
    kind: Mapped[str] = mapped_column(String, primary_key=True)
    resource_id: Mapped[UUID] = mapped_column(primary_key=True)
    finding: Mapped[str] = mapped_column(String, primary_key=True)
