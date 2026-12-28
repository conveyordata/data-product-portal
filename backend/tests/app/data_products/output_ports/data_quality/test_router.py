from datetime import UTC, datetime, timedelta

from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from app.data_products.output_ports.data_quality.enums import DataQualityStatus
from app.settings import settings
from tests.factories import (
    DatasetRoleAssignmentFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/data_products"


def _assign_update_role(output_port):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.DATASET,
        permissions=[
            AuthorizationAction.OUTPUT_PORT__UPDATE_DATA_QUALITY,
            AuthorizationAction.OUTPUT_PORT__DELETE,
        ],
    )
    DatasetRoleAssignmentFactory(
        user_id=user.id, role_id=role.id, output_port_id=output_port.id
    )
    return user


class TestDataQualityRouter:
    @staticmethod
    def _post_summary(client, dataset, payload):
        return client.post(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary",
            json=payload,
        )

    def test_post_data_quality(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        payload = {
            "overall_status": "success",
            "details_url": "https://mycustomdomain.be/run1",
            "created_at": datetime.now().isoformat(),
            "technical_assets": [
                {"name": "table1", "status": "success"},
                {"name": "table2", "status": "failure"},
            ],
        }

        post_response = client.post(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary",
            json=payload,
        )
        assert post_response.status_code == 200
        body = post_response.json()
        assert len(body["technical_assets"]) == 2
        assert body["overall_status"] == payload["overall_status"]
        assert body["details_url"] == payload["details_url"]

    def test_post_data_quality__duplicate_technical_asset_names(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        payload = {
            "overall_status": "failure",
            "created_at": datetime.now().isoformat(),
            "technical_assets": [
                {"name": "table1", "status": "success"},
                {"name": "table1", "status": "failure"},
            ],
        }

        post_response = self._post_summary(client, dataset, payload)
        assert post_response.status_code == 400
        assert (
            post_response.json()["detail"]
            == "Duplicate technical asset names in the summary"
        )

    def test_post_data_quality_no_permissions(self, client):
        dataset = OutputPortFactory()

        payload = {
            "overall_status": "success",
            "details_url": "https://mycustomdomain.be/run1",
            "created_at": datetime.now().isoformat(),
            "technical_assets": [
                {"name": "table1", "status": "success"},
                {"name": "table2", "status": "failure"},
            ],
        }

        post_response = client.post(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary",
            json=payload,
        )
        assert post_response.status_code == 403

    def test_post_data_quality_with_dimensions(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        payload = {
            "overall_status": "success",
            "created_at": datetime.now().isoformat(),
            "technical_assets": [
                {"name": "table1", "status": "success"},
            ],
            "dimensions": {"completeness": "success", "validity": "failure"},
        }

        post_response = client.post(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary",
            json=payload,
        )
        assert post_response.status_code == 200
        body = post_response.json()
        assert len(body["dimensions"]) == 2
        assert body["dimensions"]["validity"] == "failure"
        assert body["dimensions"]["completeness"] == "success"

    def test_get_latest_data_quality_result_no_results(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        get_response = client.get(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary"
        )
        assert get_response.status_code == 404
        data = get_response.json()
        assert "No data quality summary found for output port" in data["detail"]

    def test_delete_output_port_data_quality_summary(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        post_response = self._post_summary(
            client,
            dataset,
            {
                "created_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                "overall_status": "failure",
                "technical_assets": [],
            },
        )
        assert post_response.status_code == 200, post_response.text

        response = client.delete(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}"
        )
        assert response.status_code == 200

    def test_get_latest_data_quality_result(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        first_response = self._post_summary(
            client,
            dataset,
            {
                "created_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                "overall_status": "failure",
                "technical_assets": [],
            },
        )
        assert first_response.status_code == 200, first_response.text

        second_payload = {
            "created_at": datetime.now(UTC).isoformat(),
            "overall_status": "success",
            "technical_assets": [],
            "dimensions": {
                "validity": "failure",
                "completeness": "success",
            },
        }
        summary_last = self._post_summary(client, dataset, second_payload)
        assert summary_last.status_code == 200, summary_last.text

        latest_summary = summary_last.json()

        get_response = client.get(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary"
        )
        assert get_response.status_code == 200
        data = get_response.json()
        assert data["overall_status"] == DataQualityStatus.SUCCESS
        assert data["created_at"] == latest_summary["created_at"]
        assert data["dimensions"]["validity"] == DataQualityStatus.FAILURE
        assert data["dimensions"]["completeness"] == DataQualityStatus.SUCCESS

    def test_update_data_quality_summary(self, client, session):
        dataset = OutputPortFactory()
        _assign_update_role(dataset)

        create_response = self._post_summary(
            client,
            dataset,
            {
                "created_at": (datetime.now(UTC) - timedelta(days=1)).isoformat(),
                "overall_status": "failure",
                "technical_assets": [
                    {"name": "table1", "status": "success"},
                ],
            },
        )
        assert create_response.status_code == 200, create_response.text
        saved_result = create_response.json()

        updated_ts = datetime.now(UTC).isoformat()
        update_payload = {
            "overall_status": "success",
            "created_at": updated_ts,
            "technical_assets": [
                {"name": "table1", "status": "success"},
            ],
        }

        put_response = client.put(
            f"{ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/data_quality_summary/{saved_result['id']}",
            json=update_payload,
        )
        assert put_response.status_code == 200
        body = put_response.json()
        assert body["overall_status"] == update_payload["overall_status"]
        assert body["created_at"] == updated_ts.replace("+00:00", "Z")
