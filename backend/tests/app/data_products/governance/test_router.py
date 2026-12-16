from datetime import timedelta
from uuid import uuid4

import pytest

from app.authorization.roles.schema import Scope
from app.authorization.sync import AuthorizationSync
from app.data_products.governance.enums import CheckKey
from app.data_products.governance.model import (
    GovernanceEvaluationFailure,
    GovernanceOutputPortObservation,
    GovernanceResourceReference,
)
from app.data_products.governance.service import GovernanceAssessmentService
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.settings import settings
from app.shared.model import naive_utc_now
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DataQualitySummaryFactory,
    GovernanceRunFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import commit

ENDPOINT = "/api/v2/data_products"


def _save(session, product, *, evaluated_at=None, revision=1):
    service = GovernanceAssessmentService(session)
    evaluation = service.save(GovernanceRunFactory().id, service.assess(product.id))
    if evaluated_at is not None:
        evaluation.evaluated_at = evaluated_at
    evaluation.assessment_revision = revision
    session.flush()
    return evaluation


def _checks(assessment):
    return {check["key"]: check for check in assessment["checks"]}


@pytest.mark.parametrize("suffix", ["", "/history"])
def test_get_governance__hidden_data_product_is_denied(client, suffix):
    product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
    assert response.status_code == 403


@pytest.mark.parametrize("suffix", ["", "/history"])
def test_get_governance__hidden_data_product_is_visible_to_member(
    client, session, suffix
):
    product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    _save(session, product)
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[])
    DataProductRoleAssignmentFactory(
        data_product_id=product.id, role_id=role.id, identity_id=user.id
    )
    commit(session)
    response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
    assert response.status_code == 200, response.text


def test_get_governance__no_assessment_or_failure(client):
    product = DataProductFactory()
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.status_code == 200
    assert response.json() == {
        "assessment": None,
        "stale": False,
        "last_failure_at": None,
        "interrupted": False,
    }


def test_get_governance__zero_score_and_inapplicable_check_are_returned(
    client, session
):
    product = DataProductFactory(description="")
    _save(session, product)
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.status_code == 200
    assessment = response.json()["assessment"]
    assert assessment["score"] == 0
    quality = _checks(assessment)[CheckKey.REPORTED_QUALITY]
    assert quality["earned_fraction"] is None
    assert quality["reason"] == "inapplicable"


def test_get_governance__redacts_private_evidence_in_current_and_history(
    client, session
):
    product = DataProductFactory(description="Documented")
    public = OutputPortFactory(data_product=product)
    private = OutputPortFactory(
        data_product=product, access_function=OutputPortAccessFunction.PRIVATE
    )
    DataQualitySummaryFactory(
        output_port_id=private.id, overall_status=DataQualityStatus.SUCCESS
    )
    evaluation = _save(session, product)
    for suffix in ("", "/history"):
        response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
        assert response.status_code == 200, response.text
        body = response.json()
        assessment = body["assessment"] if not suffix else body["assessments"][0]
        assert assessment["score"] == evaluation.score
        checks = _checks(assessment)
        assert checks[CheckKey.DESCRIPTION]["earned_fraction"] == 1
        assert checks[CheckKey.PUBLISHED_OUTPUT_PORT] == {
            "key": CheckKey.PUBLISHED_OUTPUT_PORT,
            "redacted": True,
        }
        assert checks[CheckKey.REPORTED_QUALITY] == {
            "key": CheckKey.REPORTED_QUALITY,
            "redacted": True,
        }
        assert str(private.id) not in response.text
        assert str(public.id) not in response.text


@pytest.mark.parametrize("suffix", ["", "/history"])
def test_get_governance__member_can_view_evidence(client, session, suffix):
    product = DataProductFactory(description="Documented")
    port = OutputPortFactory(
        data_product=product, access_function=OutputPortAccessFunction.PRIVATE
    )
    report = DataQualitySummaryFactory(
        output_port_id=port.id, overall_status=DataQualityStatus.SUCCESS
    )
    _save(session, product)
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(scope=Scope.DATA_PRODUCT, permissions=[])
    DataProductRoleAssignmentFactory(
        data_product_id=product.id, role_id=role.id, identity_id=user.id
    )
    commit(session)
    response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
    assert response.status_code == 200, response.text
    body = response.json()
    checks = _checks(body["assessment"] if not suffix else body["assessments"][0])
    assert checks[CheckKey.PUBLISHED_OUTPUT_PORT]["output_port_ids"] == [str(port.id)]
    quality = checks[CheckKey.REPORTED_QUALITY]
    assert quality["earned_fraction"] == 1
    assert quality["quality_observations"][0]["summary_id"] == str(report.id)


@pytest.mark.parametrize("suffix", ["", "/history"])
def test_get_governance__deleted_output_port_redacts_check(client, session, suffix):
    port = OutputPortFactory()
    product = port.data_product
    _save(session, product)
    port_id = port.id
    session.delete(port)
    AuthorizationSync(session).invalidate(port)
    commit(session)
    response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
    assert response.status_code == 200, response.text
    body = response.json()
    assessment = body["assessment"] if not suffix else body["assessments"][0]
    checks = _checks(assessment)
    assert checks[CheckKey.PUBLISHED_OUTPUT_PORT]["redacted"] is True
    assert checks[CheckKey.REPORTED_QUALITY]["redacted"] is True
    assert str(port_id) not in response.text


@pytest.mark.parametrize("suffix", ["", "/history"])
def test_get_governance__unknown_resource_kind_is_redacted(client, session, suffix):
    product = DataProductFactory()
    evaluation = _save(session, product)
    session.add(
        GovernanceResourceReference(
            evaluation_id=evaluation.id,
            check_key=CheckKey.DESCRIPTION,
            kind="unknown",
            resource_id=uuid4(),
        )
    )
    session.flush()
    response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
    assert response.status_code == 200
    body = response.json()
    checks = _checks(body["assessment"] if not suffix else body["assessments"][0])
    assert checks[CheckKey.DESCRIPTION] == {
        "key": CheckKey.DESCRIPTION,
        "redacted": True,
    }


@pytest.mark.parametrize("suffix", ["", "/history"])
def test_get_governance__unreferenced_observation_is_redacted(client, session, suffix):
    product = DataProductFactory()
    evaluation = _save(session, product)
    session.add(
        GovernanceOutputPortObservation(
            evaluation_id=evaluation.id,
            check_key=CheckKey.REPORTED_QUALITY,
            output_port_id=uuid4(),
        )
    )
    session.flush()
    response = client.get(f"{ENDPOINT}/{product.id}/governance{suffix}")
    assert response.status_code == 200
    body = response.json()
    checks = _checks(body["assessment"] if not suffix else body["assessments"][0])
    assert checks[CheckKey.REPORTED_QUALITY] == {
        "key": CheckKey.REPORTED_QUALITY,
        "redacted": True,
    }


def test_get_governance__history_uses_recorded_revisions_and_date_window(
    client, session
):
    product = DataProductFactory()
    now = naive_utc_now()
    old = _save(session, product, evaluated_at=now - timedelta(days=200), revision=1)
    latest = _save(session, product, evaluated_at=now - timedelta(days=1), revision=2)
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.status_code == 200
    assert (
        response.json()["assessment"]["assessment_revision"]
        == latest.assessment_revision
    )
    response = client.get(f"{ENDPOINT}/{product.id}/governance/history")
    assert [item["assessment_revision"] for item in response.json()["assessments"]] == [
        2
    ]
    response = client.get(
        f"{ENDPOINT}/{product.id}/governance/history",
        params={
            "since": old.evaluated_at.date().isoformat(),
            "until": old.evaluated_at.date().isoformat(),
        },
    )
    assert [item["assessment_revision"] for item in response.json()["assessments"]] == [
        1
    ]
    response = client.get(
        f"{ENDPOINT}/{product.id}/governance/history",
        params={
            "since": now.date().isoformat(),
            "until": old.evaluated_at.date().isoformat(),
        },
    )
    assert response.status_code == 400


def test_get_governance__failure_marks_last_result_stale(client, session):
    product = DataProductFactory()
    evaluation = _save(
        session, product, evaluated_at=naive_utc_now() - timedelta(days=1)
    )
    run = GovernanceRunFactory(status="failed")
    session.add(
        GovernanceEvaluationFailure(
            run_id=run.id, data_product_id=product.id, error_type="SensitiveError"
        )
    )
    session.flush()
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.status_code == 200
    assert response.json()["stale"] is True
    assert response.json()["last_failure_at"] is not None
    assert response.json()["assessment"]["score"] == evaluation.score
    assert "SensitiveError" not in response.text
    _save(session, product, evaluated_at=naive_utc_now() + timedelta(seconds=1))
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.json()["stale"] is False
    assert response.json()["last_failure_at"] is None


def test_get_governance__failure_without_assessment(client, session):
    product = DataProductFactory()
    run = GovernanceRunFactory(status="failed")
    session.add(
        GovernanceEvaluationFailure(
            run_id=run.id, data_product_id=product.id, error_type="SensitiveError"
        )
    )
    session.flush()
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.status_code == 200
    assert response.json()["assessment"] is None
    assert response.json()["stale"] is True
    assert response.json()["last_failure_at"] is not None
    assert "SensitiveError" not in response.text


def test_get_governance__interrupted_run_marks_prior_result_stale(client, session):
    product = DataProductFactory()
    _save(session, product, evaluated_at=naive_utc_now() - timedelta(days=1))
    GovernanceRunFactory(status="interrupted", started_at=naive_utc_now())
    response = client.get(f"{ENDPOINT}/{product.id}/governance")
    assert response.status_code == 200
    assert response.json()["stale"] is True
    assert response.json()["interrupted"] is True


def test_get_governance__unknown_product_is_not_exposed(client):
    response = client.get(f"{ENDPOINT}/{uuid4()}/governance")
    assert response.status_code == 403
