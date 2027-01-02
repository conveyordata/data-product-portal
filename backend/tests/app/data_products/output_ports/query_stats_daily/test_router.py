from datetime import date, timedelta

import pytest

from app.authorization.roles.schema import Scope
from app.core.authz import REDACTION_VALUE
from app.core.authz.actions import AuthorizationAction
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.query_stats.model import (
    OutputPortQueryStatsDaily,
)
from app.settings import settings
from app.shared.model import utc_today
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    OutputPortFactory,
    OutputPortQueryStatsFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import as_user

DATA_PRODUCT_ENDPOINT = "/api/v2/data_products"


def _assign_update_role(output_port):
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.DATASET,
        permissions=[
            AuthorizationAction.OUTPUT_PORT__UPDATE_QUERY_STATS,
        ],
    )
    DatasetRoleAssignmentFactory(
        user_id=user.id, role_id=role.id, output_port_id=output_port.id
    )
    return user


class TestDatasetQueryStatsDailyRouter:
    @staticmethod
    def update_query_stats_payload():
        consumer1 = DataProductFactory()
        consumer2 = DataProductFactory()
        today = date.today()
        return [
            {
                "date": today.isoformat(),
                "consumer_data_product_id": str(consumer1.id),
                "query_count": 150,
            },
            {
                "date": (today - timedelta(days=1)).isoformat(),
                "consumer_data_product_id": str(consumer2.id),
                "query_count": 250,
            },
        ]

    def test_update_query_stats_daily_batch(self, client, session):
        """Test batch updating query stats."""
        output_port = OutputPortFactory()
        _assign_update_role(output_port)

        response = client.patch(
            f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
            json={"output_port_query_stats_updates": self.update_query_stats_payload()},
        )

        assert response.status_code == 200, response.text

        # Verify the records were created

        with as_user(session, UserFactory().id):
            stats = session.query(OutputPortQueryStatsDaily).all()
            assert len(stats) >= 2

    @pytest.mark.parametrize(
        "entry",
        [
            {"date": "2025-01-15", "query_count": -1},
            {"date": "2025-01-15", "query_count": 2**31},
            {"date": "15/01/2025", "query_count": 1},
            {"date": "2025-02-30", "query_count": 1},
            {"date": 1736899200, "query_count": 1},
            {"date": "2025-01-15T00:00:00Z", "query_count": 1},
            {"date": "2025-01-15", "query_count": True},
            {"date": "2025-01-15", "query_count": "42"},
        ],
    )
    def test_update_output_port_query_stats__invalid_entry(self, client, entry):
        output_port = OutputPortFactory()
        _assign_update_role(output_port)
        consumer = DataProductFactory()

        response = client.patch(
            f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
            json={
                "output_port_query_stats_updates": [
                    {**entry, "consumer_data_product_id": str(consumer.id)}
                ]
            },
        )

        assert response.status_code == 422, response.text

    def test_delete_output_port_query_stat__invalid_date(self, client):
        output_port = OutputPortFactory()
        _assign_update_role(output_port)

        response = client.request(
            "DELETE",
            f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
            json={
                "date": "15/01/2025",
                "consumer_data_product_id": str(DataProductFactory().id),
            },
        )

        assert response.status_code == 422, response.text

    def test_get_query_stats(self, client, session):
        """Test getting query stats for a dataset."""
        dataset = OutputPortFactory()
        consumer1 = DataProductFactory()
        consumer2 = DataProductFactory()
        today = date.today()
        yesterday = today - timedelta(days=1)

        OutputPortQueryStatsFactory(
            date=today,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer1.id,
            query_count=150,
        )
        OutputPortQueryStatsFactory(
            date=yesterday,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer2.id,
            query_count=250,
        )

        # Use day granularity with small day_range to avoid excessive bucket filling
        response = client.get(
            f"{DATA_PRODUCT_ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/query_stats",
            params={"granularity": "day", "day_range": 7},
        )

        assert response.status_code == 200

        data = response.json()
        assert "output_port_query_stats_responses" in data
        stats = data["output_port_query_stats_responses"]

        # Find the actual data points (non-zero query counts)
        actual_stats = [stat for stat in stats if stat["query_count"] > 0]
        assert len(actual_stats) == 2

        for stat in actual_stats:
            assert "date" in stat
            assert "consumer_data_product_id" in stat
            assert "query_count" in stat
            assert stat["query_count"] in [150, 250]

    def test_delete_query_stat(self, client, session):
        output_port = OutputPortFactory()
        _assign_update_role(output_port)
        consumer = DataProductFactory()
        today = date.today()

        OutputPortQueryStatsFactory(
            date=today,
            output_port_id=output_port.id,
            consumer_data_product_id=consumer.id,
            query_count=200,
        )

        response = client.request(
            "DELETE",
            f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
            json={
                "date": today.isoformat(),
                "consumer_data_product_id": str(consumer.id),
            },
        )

        assert response.status_code == 200
        with as_user(session, UserFactory().id):
            stats = session.query(OutputPortQueryStatsDaily).all()
            assert stats == []

    def test_get_query_stats_with_query_params(self, client, session):
        dataset = OutputPortFactory()
        consumer = DataProductFactory()
        base_date = date.today() - timedelta(days=7)
        start_of_week = base_date - timedelta(days=base_date.weekday())
        middle_of_week = start_of_week + timedelta(days=2)
        old_date = date.today() - timedelta(days=150)

        OutputPortQueryStatsFactory(
            date=start_of_week,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=50,
        )
        OutputPortQueryStatsFactory(
            date=middle_of_week,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=75,
        )
        OutputPortQueryStatsFactory(
            date=old_date,
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=125,
        )

        response = client.get(
            f"{DATA_PRODUCT_ENDPOINT}/{dataset.data_product.id}/output_ports/{dataset.id}/query_stats",
            params={"granularity": "week", "day_range": 90},
        )

        assert response.status_code == 200
        data = response.json()
        stats = data["output_port_query_stats_responses"]

        # The service fills missing buckets, so we'll get all weeks in the 90-day range
        # Find the week with actual data (start_of_week and middle_of_week are in same week)
        # They should be aggregated together: 50 + 75 = 125
        actual_stats = [stat for stat in stats if stat["query_count"] > 0]
        assert len(actual_stats) == 1
        assert actual_stats[0]["date"] == start_of_week.isoformat()
        assert actual_stats[0]["query_count"] == 125

        # Verify that all stats have the expected structure
        for stat in stats:
            assert "date" in stat
            assert "consumer_data_product_id" in stat
            assert "query_count" in stat
            assert "consumer_data_product_name" in stat

    def test_get_output_port_query_stats__day_range_too_large(self, client):
        output_port = OutputPortFactory()

        response = client.get(
            f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
            params={"day_range": 3651},
        )

        assert response.status_code == 422, response.text

    def test_get_output_port_query_stats__redacts_hidden_consumer_consistently(
        self, client
    ):
        output_port = OutputPortFactory()
        hidden = DataProductFactory(
            name="Hidden Consumer", visibility=DataProductVisibility.HIDDEN
        )
        visible = DataProductFactory(
            name="Visible Consumer", visibility=DataProductVisibility.DISCOVERABLE
        )
        day = utc_today() - timedelta(days=1)
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden.id,
            query_count=100,
        )
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=visible.id,
            query_count=10,
        )

        expected = [
            (str(hidden.id), REDACTION_VALUE, 100),
            (str(visible.id), "Visible Consumer", 10),
        ]
        for granularity in ("day", "week", "month"):
            response = client.get(
                f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
                params={"granularity": granularity, "day_range": 40},
            )
            assert response.status_code == 200, response.text
            stats = response.json()["output_port_query_stats_responses"]
            actual = [
                (
                    stat["consumer_data_product_id"],
                    stat["consumer_data_product_name"],
                    stat["query_count"],
                )
                for stat in stats
                if stat["query_count"] > 0
            ]
            assert actual == expected
            hidden_entries = [
                stat
                for stat in stats
                if stat["consumer_data_product_id"] == str(hidden.id)
            ]
            assert all(
                stat["consumer_data_product_name"] == REDACTION_VALUE
                for stat in hidden_entries
            )

    def test_get_output_port_query_stats__member_sees_hidden_consumer_name(
        self, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory()
        hidden = DataProductFactory(
            name="Hidden Member Consumer", visibility=DataProductVisibility.HIDDEN
        )
        DataProductRoleAssignmentFactory(
            data_product_id=hidden.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        day = utc_today() - timedelta(days=1)
        OutputPortQueryStatsFactory(
            date=day,
            output_port_id=output_port.id,
            consumer_data_product_id=hidden.id,
            query_count=100,
        )

        for granularity in ("day", "week", "month"):
            response = client.get(
                f"{DATA_PRODUCT_ENDPOINT}/{output_port.data_product.id}/output_ports/{output_port.id}/query_stats",
                params={"granularity": granularity, "day_range": 40},
            )
            assert response.status_code == 200, response.text
            stats = response.json()["output_port_query_stats_responses"]
            actual = [
                (
                    stat["consumer_data_product_id"],
                    stat["consumer_data_product_name"],
                    stat["query_count"],
                )
                for stat in stats
                if stat["query_count"] > 0
            ]
            assert actual == [(str(hidden.id), "Hidden Member Consumer", 100)]

    def test_delete_data_product_cascades_query_stats_daily(self, client, session):
        """Regression test: Verify that deleting a data product via API cascade deletes query stats."""

        data_product = DataProductFactory()
        dataset = OutputPortFactory(data_product=data_product, tags=[])
        consumer = DataProductFactory()

        OutputPortQueryStatsFactory(
            date=date(2024, 1, 15),
            output_port_id=dataset.id,
            consumer_data_product_id=consumer.id,
            query_count=150,
        )

        # Store dataset_id before deletion (dataset object will be deleted)
        dataset_id = dataset.id

        # Verify query stats exist before deletion

        with as_user(session, UserFactory().id):
            stats_before = (
                session.query(OutputPortQueryStatsDaily)
                .filter_by(output_port_id=dataset_id)
                .all()
            )
            assert len(stats_before) == 1, "Should have 1 query stat before deletion"

        # Set up authorization to allow data product deletion
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.DATA_PRODUCT,
            permissions=[AuthorizationAction.DATA_PRODUCT__DELETE],
        )
        DataProductRoleAssignmentFactory(
            identity_id=user.id, role_id=role.id, data_product_id=data_product.id
        )

        # Delete the data product via API
        response = client.delete(f"{DATA_PRODUCT_ENDPOINT}/{data_product.id}")
        assert response.status_code == 200, "Data product deletion should succeed"

        # Verify that query stats are cascade deleted by the database
        # (This happens because deleting the data product cascades to delete the dataset,
        # and deleting the dataset cascades to delete the query stats)
        with as_user(session, UserFactory().id):
            stats_after = (
                session.query(OutputPortQueryStatsDaily)
                .filter_by(output_port_id=dataset_id)
                .all()
            )
            assert len(stats_after) == 0, (
                "Query stats should be cascade deleted when data product (and its dataset) is deleted"
            )
