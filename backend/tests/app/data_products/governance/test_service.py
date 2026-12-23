from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from fastapi import HTTPException

from app.data_products.governance.enums import CheckKey, CheckReason
from app.data_products.governance.service import GovernanceAssessmentService
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.output_ports.status import OutputPortStatus
from tests.factories import (
    DataProductFactory,
    DataQualitySummaryFactory,
    OutputPortFactory,
    UserFactory,
)
from tests.session_util import as_user


class TestGovernanceAssessmentService:
    @pytest.mark.parametrize(
        ("description", "earned"),
        [(None, 0), ("", 0), (" \n ", 0), ("Documented", 1)],
    )
    def test_assess__description_and_no_active_output_ports(
        self, session, description, earned
    ):
        product = DataProductFactory(description=description, about="About")
        OutputPortFactory(data_product=product, status=OutputPortStatus.ARCHIVED)

        result = GovernanceAssessmentService(session).assess(product.id)
        checks = {check.key: check for check in result.checks}

        assert result.score == pytest.approx(100 * (earned + 1) / 3)
        assert checks[CheckKey.DESCRIPTION].earned_fraction == earned
        assert checks[CheckKey.DATA_PRODUCT_ABOUT].earned_fraction == 1
        assert checks[CheckKey.PUBLISHED_OUTPUT_PORT].earned_fraction == 0
        assert checks[CheckKey.REPORTED_QUALITY].earned_fraction is None
        assert checks[CheckKey.REPORTED_QUALITY].reason is CheckReason.INAPPLICABLE
        assert checks[CheckKey.REPORTED_QUALITY].eligible_count == 0
        serialized = result.model_dump(mode="json")["checks"][3]
        assert serialized["key"] == "reported_quality"
        assert serialized["reason"] == "inapplicable"

    @pytest.mark.parametrize(
        ("about", "earned"),
        [
            (None, 0),
            ("", 0),
            ("<p></p>", 0),
            ("<p>&nbsp;</p>", 0),
            ("<p>How to use</p>", 1),
        ],
    )
    def test_assess__about(self, session, about, earned):
        product = DataProductFactory(about=about)

        result = GovernanceAssessmentService(session).assess(product.id)
        check = next(
            check for check in result.checks if check.key == CheckKey.DATA_PRODUCT_ABOUT
        )

        assert check.earned_fraction == earned
        assert check.observed_count == earned

    def test_assess__quality_counts_only_active_ports_of_the_product(self, session):
        product = DataProductFactory(description="Documented")
        passing = OutputPortFactory(data_product=product)
        missing = OutputPortFactory(data_product=product)
        archived = OutputPortFactory(
            data_product=product, status=OutputPortStatus.ARCHIVED
        )
        unrelated = OutputPortFactory()
        summary = DataQualitySummaryFactory(
            output_port_id=passing.id, overall_status=DataQualityStatus.SUCCESS
        )
        DataQualitySummaryFactory(
            output_port_id=archived.id, overall_status=DataQualityStatus.FAILURE
        )
        DataQualitySummaryFactory(
            output_port_id=unrelated.id, overall_status=DataQualityStatus.FAILURE
        )

        result = GovernanceAssessmentService(session).assess(product.id)
        checks = {check.key: check for check in result.checks}
        quality = checks[CheckKey.REPORTED_QUALITY]
        observations = {
            item.output_port_id: item for item in quality.quality_observations
        }

        assert result.score == pytest.approx(100 * 3.5 / 4)
        assert checks[CheckKey.PUBLISHED_OUTPUT_PORT].observed_count == 2
        assert set(checks[CheckKey.PUBLISHED_OUTPUT_PORT].output_port_ids) == {
            passing.id,
            missing.id,
        }
        assert quality.earned_fraction == 0.5
        assert quality.observed_count == 1
        assert quality.eligible_count == 2
        assert quality.output_port_ids == []
        assert set(observations) == {passing.id, missing.id}
        assert observations[passing.id].summary_id == summary.id
        assert observations[passing.id].reported_at == summary.created_at
        assert observations[passing.id].status == DataQualityStatus.SUCCESS
        assert observations[missing.id].summary_id is None
        assert observations[missing.id].reported_at is None
        assert observations[missing.id].status is None

    @pytest.mark.parametrize("quality_status", list(DataQualityStatus))
    def test_assess__only_successful_quality_reports_pass(
        self, session, quality_status
    ):
        port = OutputPortFactory(data_product__description="Documented")
        DataQualitySummaryFactory(output_port_id=port.id, overall_status=quality_status)

        result = GovernanceAssessmentService(session).assess(port.data_product_id)
        quality = next(
            check for check in result.checks if check.key == CheckKey.REPORTED_QUALITY
        )

        assert quality.earned_fraction == (
            1 if quality_status == DataQualityStatus.SUCCESS else 0
        )
        assert result.score == pytest.approx(
            100 if quality_status == DataQualityStatus.SUCCESS else 75
        )

    def test_assess__uses_latest_quality_report_and_id_tiebreaker(self, session):
        port = OutputPortFactory(data_product__description="Documented")
        now = datetime.now(UTC)
        DataQualitySummaryFactory(
            id=UUID(int=3),
            output_port_id=port.id,
            created_at=now - timedelta(days=1),
            overall_status=DataQualityStatus.SUCCESS,
        )
        DataQualitySummaryFactory(
            id=UUID(int=1),
            output_port_id=port.id,
            created_at=now,
            overall_status=DataQualityStatus.SUCCESS,
        )
        latest = DataQualitySummaryFactory(
            id=UUID(int=2),
            output_port_id=port.id,
            created_at=now,
            overall_status=DataQualityStatus.WARNING,
        )

        result = GovernanceAssessmentService(session).assess(port.data_product_id)
        quality = next(
            check for check in result.checks if check.key == CheckKey.REPORTED_QUALITY
        )

        assert quality.earned_fraction == 0
        assert quality.quality_observations[0].summary_id == latest.id
        assert quality.quality_observations[0].status == DataQualityStatus.WARNING

    def test_assess__includes_private_output_ports_in_shared_score(self, session):
        port = OutputPortFactory(
            data_product__description="Documented",
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        user = UserFactory()

        with as_user(session, user.id):
            result = GovernanceAssessmentService(session).assess(port.data_product_id)

        assert result.score == pytest.approx(75)
        quality = next(
            check for check in result.checks if check.key == CheckKey.REPORTED_QUALITY
        )
        assert quality.quality_observations[0].output_port_id == port.id
        assert quality.quality_observations[0].status is None

    def test_assess__missing_product_raises(self, session):
        with pytest.raises(HTTPException) as error:
            GovernanceAssessmentService(session).assess(uuid4())

        assert error.value.status_code == 404
