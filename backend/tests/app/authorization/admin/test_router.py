from datetime import datetime, timezone

from fastapi import status
from fastapi.testclient import TestClient

from app.authorization.admin.elevations import AdminElevations
from app.settings import settings
from tests.admin_util import eligible_user, in_minutes, privileged_role
from tests.factories import (
    AdminElevationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    OutputPortFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/authz/admin"


class TestAdminRouter:
    def test_become_admin__allows_admin_actions(self, client: TestClient):
        eligible_user(external_id=settings.DEFAULT_USERNAME)
        ds = OutputPortFactory()

        delete = client.delete(
            f"/api/v2/data_products/{ds.data_product_id}/output_ports/{ds.id}"
        )
        assert delete.status_code == status.HTTP_403_FORBIDDEN

        response = client.post(
            ENDPOINT,
            json={"expiry": in_minutes(10).isoformat()},
        )
        assert response.status_code == status.HTTP_200_OK

        delete = client.delete(
            f"/api/v2/data_products/{ds.data_product_id}/output_ports/{ds.id}"
        )
        assert delete.status_code == status.HTTP_200_OK

    def test_become_admin__refuses_without_the_permission(
        self, client: TestClient, session
    ):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)

        response = client.post(
            ENDPOINT,
            json={"expiry": in_minutes(10).isoformat()},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN
        assert AdminElevations(session).is_admin(me.id) is False

    def test_become_admin__eligible_through_group(self, client: TestClient):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=me)
        GlobalRoleAssignmentFactory(identity_id=group.id, role_id=privileged_role().id)

        response = client.post(
            ENDPOINT,
            json={"expiry": in_minutes(10).isoformat()},
        )

        assert response.status_code == status.HTTP_200_OK

    def test_become_admin__elevated_user_without_permission_cannot_renew(
        self, client: TestClient
    ):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        AdminElevationFactory(user_id=me.id)

        response = client.post(
            ENDPOINT,
            json={"expiry": in_minutes(10).isoformat()},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_become_admin__rejects_expiry_in_the_past(
        self, client: TestClient, session
    ):
        user = eligible_user(external_id=settings.DEFAULT_USERNAME)

        response = client.post(
            ENDPOINT,
            json={"expiry": "2024-12-31T23:59:59Z"},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert AdminElevations(session).is_admin(user.id) is False

    def test_become_admin__rejects_expiry_over_one_hour(
        self, client: TestClient, session
    ):
        user = eligible_user(external_id=settings.DEFAULT_USERNAME)

        response = client.post(
            ENDPOINT,
            json={"expiry": in_minutes(61).isoformat()},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert AdminElevations(session).is_admin(user.id) is False

    def test_revoke_admin__succeeds_with_and_without_an_elevation(
        self, client: TestClient, session
    ):
        me = eligible_user(external_id=settings.DEFAULT_USERNAME)

        response = client.delete(ENDPOINT)
        assert response.status_code == status.HTTP_200_OK
        response = client.post(
            ENDPOINT,
            json={"expiry": in_minutes(10).isoformat()},
        )
        assert response.status_code == status.HTTP_200_OK

        response = client.delete(ENDPOINT)
        assert response.status_code == status.HTTP_200_OK
        assert AdminElevations(session).is_admin(me.id) is False

    def test_get_admin_elevation__none(self, client: TestClient):
        response = client.get(ENDPOINT)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"elevation": "none", "expiry": None}

    def test_get_admin_elevation__temporary(self, client: TestClient, admin):
        response = client.get(ENDPOINT)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["elevation"] == "temporary"
        assert response.json()["expiry"].endswith("Z")
        assert datetime.fromisoformat(response.json()["expiry"]).tzinfo == timezone.utc

    def test_get_admin_elevation__permanent_wins_over_temporary(
        self, client: TestClient, admin
    ):
        AdminElevationFactory(user_id=admin.id, expiry=None)

        response = client.get(ENDPOINT)

        assert response.json() == {"elevation": "permanent", "expiry": None}
