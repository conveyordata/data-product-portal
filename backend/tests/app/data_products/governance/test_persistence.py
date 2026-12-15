from uuid import uuid4

import pytest
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError

from app.authorization.sync import AuthorizationSync
from app.data_products.governance.enums import CheckKey, CheckReason, ResourceKind
from app.data_products.governance.model import (
    GovernanceCheckResult,
    GovernanceEvaluation,
    GovernancePortObservation,
    GovernanceResourceReference,
    GovernanceRun,
)
from app.data_products.governance.persistence import (
    ASSESSMENT_DEFINITIONS,
    ASSESSMENT_REVISION,
    GovernancePersistenceService,
)
from app.data_products.governance.service import GovernanceAssessmentService
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.service import DataProductService
from tests.factories import (
    DataProductFactory,
    DataQualitySummaryFactory,
    OutputPortFactory,
)


def new_run(session):
    run = GovernanceRun()
    session.add(run)
    session.flush()
    return run


class TestGovernancePersistenceService:
    def test_save__snapshots_quality_and_references(self, session):
        product = DataProductFactory(description="Documented")
        passing = OutputPortFactory(data_product=product)
        missing = OutputPortFactory(data_product=product)
        report = DataQualitySummaryFactory(
            output_port_id=passing.id, overall_status=DataQualityStatus.SUCCESS
        )
        report_id, reported_at = report.id, report.created_at
        assessment = GovernanceAssessmentService(session).assess(product.id)
        evaluation = GovernancePersistenceService(session).save(
            new_run(session).id, assessment
        )
        evaluation_id = evaluation.id

        report.overall_status = DataQualityStatus.FAILURE
        session.flush()
        session.delete(report)
        session.flush()
        session.expire_all()

        stored = session.get(GovernanceEvaluation, evaluation_id)
        assert stored.score == pytest.approx(100 * 2.5 / 3)
        assert stored.assessment_revision == ASSESSMENT_REVISION
        assert {
            definition.key
            for definition in ASSESSMENT_DEFINITIONS[stored.assessment_revision]
        } == set(CheckKey)
        observations = {
            item.output_port_id: item
            for item in session.scalars(
                select(GovernancePortObservation).where(
                    GovernancePortObservation.evaluation_id == evaluation_id
                )
            )
        }
        assert observations[passing.id].summary_id == report_id
        assert observations[passing.id].reported_at == reported_at.replace(tzinfo=None)
        assert observations[passing.id].overall_status == DataQualityStatus.SUCCESS
        assert observations[missing.id].summary_id is None
        assert observations[missing.id].reported_at is None
        assert observations[missing.id].overall_status is None
        references = session.scalars(
            select(GovernanceResourceReference).where(
                GovernanceResourceReference.evaluation_id == evaluation_id
            )
        ).all()
        assert {(ref.check_key, ref.kind, ref.resource_id) for ref in references} == {
            (key, ResourceKind.OUTPUT_PORT, port.id)
            for key in (CheckKey.PUBLISHED_OUTPUT_PORT, CheckKey.REPORTED_QUALITY)
            for port in (passing, missing)
        }

    def test_save__no_active_output_ports(self, session):
        product = DataProductFactory(description="Documented")
        assessment = GovernanceAssessmentService(session).assess(product.id)
        evaluation = GovernancePersistenceService(session).save(
            new_run(session).id, assessment
        )
        quality = session.get(
            GovernanceCheckResult, (evaluation.id, CheckKey.REPORTED_QUALITY)
        )
        assert evaluation.score == 50
        assert quality.earned_fraction is None
        assert quality.reason == CheckReason.INAPPLICABLE
        assert quality.eligible_count == 0

    def test_save__duplicate_product_in_run_is_rejected(self, session):
        product = DataProductFactory()
        assessment = GovernanceAssessmentService(session).assess(product.id)
        run = new_run(session)
        service = GovernancePersistenceService(session)
        service.save(run.id, assessment)
        with pytest.raises(IntegrityError), session.begin_nested():
            service.save(run.id, assessment)
        assert (
            session.scalar(select(func.count()).select_from(GovernanceEvaluation)) == 1
        )

    def test_save__transaction_rollback_removes_complete_evaluation(self, session):
        product = DataProductFactory()
        assessment = GovernanceAssessmentService(session).assess(product.id)
        run = new_run(session)
        transaction = session.begin_nested()
        GovernancePersistenceService(session).save(run.id, assessment)
        transaction.rollback()
        assert (
            session.scalar(select(func.count()).select_from(GovernanceEvaluation)) == 0
        )
        assert (
            session.scalar(select(func.count()).select_from(GovernanceCheckResult)) == 0
        )

    def test_save__deleted_output_port_keeps_historical_evidence(self, session):
        port = OutputPortFactory()
        port_id = port.id
        report = DataQualitySummaryFactory(
            output_port_id=port_id, overall_status=DataQualityStatus.SUCCESS
        )
        report_id = report.id
        assessment = GovernanceAssessmentService(session).assess(port.data_product_id)
        evaluation = GovernancePersistenceService(session).save(
            new_run(session).id, assessment
        )
        evaluation_id = evaluation.id
        session.delete(port)
        AuthorizationSync(session).invalidate(port)
        session.flush()
        session.expire_all()
        observation = session.get(
            GovernancePortObservation,
            (evaluation_id, CheckKey.REPORTED_QUALITY, port_id),
        )
        assert observation.summary_id == report_id
        assert observation.overall_status == DataQualityStatus.SUCCESS
        assert (
            session.scalar(
                select(func.count())
                .select_from(GovernanceResourceReference)
                .where(
                    GovernanceResourceReference.evaluation_id == evaluation_id,
                    GovernanceResourceReference.resource_id == port_id,
                )
            )
            == 2
        )

    def test_delete__data_product_cascades_assessment(self, session):
        product = DataProductFactory()
        assessment = GovernanceAssessmentService(session).assess(product.id)
        evaluation = GovernancePersistenceService(session).save(
            new_run(session).id, assessment
        )
        evaluation_id = evaluation.id
        DataProductService(session).remove_data_product(product.id)
        session.flush()
        assert (
            session.scalar(
                select(func.count())
                .select_from(GovernanceEvaluation)
                .where(GovernanceEvaluation.id == evaluation_id)
            )
            == 0
        )
        assert (
            session.scalar(select(func.count()).select_from(GovernanceCheckResult)) == 0
        )

    @pytest.mark.parametrize(
        "contradiction",
        ["score", "fraction", "missing_check", "missing_reference", "partial_report"],
    )
    def test_save__contradictory_evidence_is_not_published(
        self, session, contradiction
    ):
        port = OutputPortFactory(data_product__description="Documented")
        assessment = GovernanceAssessmentService(session).assess(port.data_product_id)
        if contradiction == "score":
            assessment.score = 99
        elif contradiction == "fraction":
            assessment.checks[2].earned_fraction = 1
        elif contradiction == "missing_check":
            assessment.checks.pop()
        elif contradiction == "missing_reference":
            assessment.checks[1].output_port_ids.clear()
        else:
            assessment.checks[2].quality_observations[0].summary_id = uuid4()
        with pytest.raises(ValueError, match="Assessment"):
            GovernancePersistenceService(session).save(new_run(session).id, assessment)
        assert (
            session.scalar(select(func.count()).select_from(GovernanceEvaluation)) == 0
        )

    @pytest.mark.parametrize(
        ("model", "values"),
        [
            (GovernanceEvaluation, {"score": 101}),
            (GovernanceCheckResult, {"earned_fraction": 2}),
            (GovernanceCheckResult, {"observed_count": -1}),
        ],
    )
    def test_save__database_rejects_invalid_values(self, session, model, values):
        product = DataProductFactory()
        assessment = GovernanceAssessmentService(session).assess(product.id)
        evaluation = GovernancePersistenceService(session).save(
            new_run(session).id, assessment
        )
        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(
                update(model)
                .where(
                    model.evaluation_id == evaluation.id
                    if model == GovernanceCheckResult
                    else model.id == evaluation.id
                )
                .values(**values)
            )

    def test_delete__evaluation_cascades_evidence(self, session):
        port = OutputPortFactory()
        assessment = GovernanceAssessmentService(session).assess(port.data_product_id)
        evaluation = GovernancePersistenceService(session).save(
            new_run(session).id, assessment
        )
        session.execute(
            delete(GovernanceEvaluation).where(GovernanceEvaluation.id == evaluation.id)
        )
        assert (
            session.scalar(select(func.count()).select_from(GovernanceCheckResult)) == 0
        )
        assert (
            session.scalar(select(func.count()).select_from(GovernancePortObservation))
            == 0
        )
        assert (
            session.scalar(
                select(func.count()).select_from(GovernanceResourceReference)
            )
            == 0
        )
