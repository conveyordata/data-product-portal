import pytest
from sqlalchemy import delete, func, insert, select, update
from sqlalchemy.exc import IntegrityError

from app.authorization.sync import AuthorizationSync
from app.data_products.governance.enums import CheckKey, CheckReason, ResourceKind
from app.data_products.governance.model import (
    GovernanceCheckResult,
    GovernanceEvaluation,
    GovernanceOutputPortObservation,
    GovernanceResourceReference,
)
from app.data_products.governance.service import (
    ASSESSMENT_DEFINITIONS,
    ASSESSMENT_REVISION,
    GovernanceAssessmentService,
)
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.service import DataProductService
from tests.factories import (
    DataProductFactory,
    DataQualitySummaryFactory,
    GovernanceRunFactory,
    OutputPortFactory,
)


class TestGovernanceAssessmentService:
    def test_save__snapshots_quality_and_references(self, session):
        product = DataProductFactory(description="Documented")
        passing = OutputPortFactory(data_product=product)
        missing = OutputPortFactory(data_product=product)
        report = DataQualitySummaryFactory(
            output_port_id=passing.id, overall_status=DataQualityStatus.SUCCESS
        )
        report_id, reported_at = report.id, report.created_at
        assessment = GovernanceAssessmentService(session).assess(product.id)
        evaluation = GovernanceAssessmentService(session).save(
            GovernanceRunFactory().id, assessment
        )
        evaluation_id = evaluation.id

        report.overall_status = DataQualityStatus.FAILURE
        session.flush()
        session.delete(report)
        session.flush()
        session.expire_all()

        stored = session.get(GovernanceEvaluation, evaluation_id)
        assert stored.score == pytest.approx(100 * 3.5 / 4)
        assert stored.assessment_revision == ASSESSMENT_REVISION
        assert set(ASSESSMENT_DEFINITIONS[stored.assessment_revision]) == set(CheckKey)
        observations = {
            item.output_port_id: item
            for item in session.scalars(
                select(GovernanceOutputPortObservation).where(
                    GovernanceOutputPortObservation.evaluation_id == evaluation_id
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
        evaluation = GovernanceAssessmentService(session).save(
            GovernanceRunFactory().id, assessment
        )
        quality = session.get(
            GovernanceCheckResult, (evaluation.id, CheckKey.REPORTED_QUALITY)
        )
        assert evaluation.score == pytest.approx(200 / 3)
        assert quality.earned_fraction is None
        assert quality.reason == CheckReason.INAPPLICABLE
        assert quality.eligible_count == 0

    def test_save__duplicate_resource_reference_is_rejected(self, session):
        port = OutputPortFactory()
        service = GovernanceAssessmentService(session)
        assessment = service.assess(port.data_product_id)
        evaluation = service.save(GovernanceRunFactory().id, assessment)

        with pytest.raises(IntegrityError), session.begin_nested():
            session.execute(
                insert(GovernanceResourceReference).values(
                    evaluation_id=evaluation.id,
                    check_key=CheckKey.PUBLISHED_OUTPUT_PORT,
                    kind=ResourceKind.OUTPUT_PORT,
                    resource_id=port.id,
                )
            )

    def test_save__duplicate_product_in_run_is_rejected(self, session):
        product = DataProductFactory()
        assessment = GovernanceAssessmentService(session).assess(product.id)
        run = GovernanceRunFactory()
        service = GovernanceAssessmentService(session)
        service.save(run.id, assessment)
        with pytest.raises(IntegrityError), session.begin_nested():
            service.save(run.id, assessment)
        assert (
            session.scalar(select(func.count()).select_from(GovernanceEvaluation)) == 1
        )

    def test_save__transaction_rollback_removes_complete_evaluation(self, session):
        product = DataProductFactory()
        assessment = GovernanceAssessmentService(session).assess(product.id)
        run = GovernanceRunFactory()
        transaction = session.begin_nested()
        GovernanceAssessmentService(session).save(run.id, assessment)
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
        evaluation = GovernanceAssessmentService(session).save(
            GovernanceRunFactory().id, assessment
        )
        evaluation_id = evaluation.id
        session.delete(port)
        AuthorizationSync(session).invalidate(port)
        session.flush()
        session.expire_all()
        observation = session.get(
            GovernanceOutputPortObservation,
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
        evaluation = GovernanceAssessmentService(session).save(
            GovernanceRunFactory().id, assessment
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
        evaluation = GovernanceAssessmentService(session).save(
            GovernanceRunFactory().id, assessment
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
        evaluation = GovernanceAssessmentService(session).save(
            GovernanceRunFactory().id, assessment
        )
        session.execute(
            delete(GovernanceEvaluation).where(GovernanceEvaluation.id == evaluation.id)
        )
        assert (
            session.scalar(select(func.count()).select_from(GovernanceCheckResult)) == 0
        )
        assert (
            session.scalar(
                select(func.count()).select_from(GovernanceOutputPortObservation)
            )
            == 0
        )
        assert (
            session.scalar(
                select(func.count()).select_from(GovernanceResourceReference)
            )
            == 0
        )
