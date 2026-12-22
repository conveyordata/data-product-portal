import factory

from app.data_products.governance.enums import CheckKey, ResourceKind
from app.data_products.governance.model import (
    GovernanceCheckResult,
    GovernanceEvaluation,
    GovernanceEvaluationFailure,
    GovernanceOutputPortObservation,
    GovernanceResourceReference,
)
from app.shared.model import naive_utc_now

from .data_product import DataProductFactory
from .governance_run import GovernanceRunFactory
from .model_factory import ModelFactory
from .output_port import OutputPortFactory


class GovernanceEvaluationFactory(ModelFactory[GovernanceEvaluation]):
    class Meta:
        model = GovernanceEvaluation

    run_id = factory.LazyFunction(lambda: GovernanceRunFactory().id)
    data_product_id = factory.LazyFunction(lambda: DataProductFactory().id)
    score = 100
    assessment_revision = 1


class GovernanceCheckResultFactory(ModelFactory[GovernanceCheckResult]):
    class Meta:
        model = GovernanceCheckResult

    evaluation_id = factory.LazyFunction(lambda: GovernanceEvaluationFactory().id)
    check_key = CheckKey.DESCRIPTION
    earned_fraction = 1.0
    observed_at = factory.LazyFunction(naive_utc_now)
    observed_count = 1


class GovernanceResourceReferenceFactory(ModelFactory[GovernanceResourceReference]):
    class Meta:
        model = GovernanceResourceReference

    check_key = CheckKey.DESCRIPTION
    evaluation_id = factory.LazyAttribute(
        lambda o: GovernanceCheckResultFactory(check_key=o.check_key).evaluation_id
    )
    kind = ResourceKind.OUTPUT_PORT
    resource_id = factory.LazyFunction(lambda: OutputPortFactory().id)


class GovernanceOutputPortObservationFactory(
    ModelFactory[GovernanceOutputPortObservation]
):
    class Meta:
        model = GovernanceOutputPortObservation

    check_key = CheckKey.REPORTED_QUALITY
    evaluation_id = factory.LazyAttribute(
        lambda o: GovernanceCheckResultFactory(check_key=o.check_key).evaluation_id
    )
    output_port_id = factory.LazyFunction(lambda: OutputPortFactory().id)


class GovernanceEvaluationFailureFactory(ModelFactory[GovernanceEvaluationFailure]):
    class Meta:
        model = GovernanceEvaluationFailure

    run_id = factory.LazyFunction(lambda: GovernanceRunFactory(status="failed").id)
    data_product_id = factory.LazyFunction(lambda: DataProductFactory().id)
    error_type = "EvaluationError"
