from datetime import UTC, datetime, timedelta

from fastapi import status
from fastapi.testclient import TestClient

from app.authorization.admin.elevations import AdminElevations
from app.authorization.casbin_sync import CasbinSync
from app.authorization.roles.schema import Role, Scope
from app.core.authz.actions import AuthorizationAction
from app.settings import settings
from app.users.schema import User
from tests.factories import (
    AdminElevationFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)

ENDPOINT = "/api/v2/authz/admin"


class TestAdminRouter:
    def test_become_admin__allows_admin_actions(self, client: TestClient):
        _eligible()
        ds = OutputPortFactory()

        delete = client.delete(
            f"/api/v2/data_products/{ds.data_product_id}/output_ports/{ds.id}"
        )
        assert delete.status_code == status.HTTP_403_FORBIDDEN

        response = client.post(
            ENDPOINT,
            json={"expiry": _in_minutes(10)},
        )
        assert response.status_code == status.HTTP_200_OK

        delete = client.delete(
            f"/api/v2/data_products/{ds.data_product_id}/output_ports/{ds.id}"
        )
        assert delete.status_code == status.HTTP_200_OK

    def test_become_admin__refuses_without_the_permission(self, client: TestClient):
        UserFactory(external_id=settings.DEFAULT_USERNAME)

        response = client.post(
            ENDPOINT,
            json={"expiry": _in_minutes(10)},
        )
        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_become_admin__eligible_through_group(self, client: TestClient, session):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=me)
        GlobalRoleAssignmentFactory(identity_id=group.id, role_id=_privileged_role().id)
        CasbinSync(session).rebuild()

        response = client.post(
            ENDPOINT,
            json={"expiry": _in_minutes(10)},
        )

        assert response.status_code == status.HTTP_200_OK

    def test_become_admin__elevated_user_without_permission_cannot_renew(
        self, client: TestClient
    ):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        AdminElevationFactory(user_id=me.id)

        response = client.post(
            ENDPOINT,
            json={"expiry": _in_minutes(10)},
        )

        assert response.status_code == status.HTTP_403_FORBIDDEN

    def test_become_admin__rejects_expiry_in_the_past(
        self, client: TestClient, session
    ):
        user = _eligible()

        response = client.post(
            ENDPOINT,
            json={"expiry": "2024-12-31T23:59:59Z"},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert AdminElevations(session).is_admin(user.id) is False

    def test_become_admin__rejects_expiry_over_one_hour(
        self, client: TestClient, session
    ):
        user = _eligible()

        response = client.post(
            ENDPOINT,
            json={"expiry": _in_minutes(61)},
        )

        assert response.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
        assert AdminElevations(session).is_admin(user.id) is False

    def test_revoke_admin__succeeds_with_and_without_an_elevation(
        self, client: TestClient
    ):
        _eligible()

        response = client.delete(ENDPOINT)
        assert response.status_code == status.HTTP_200_OK
        response = client.post(
            ENDPOINT,
            json={"expiry": _in_minutes(10)},
        )
        assert response.status_code == status.HTTP_200_OK

        response = client.delete(ENDPOINT)
        assert response.status_code == status.HTTP_200_OK

    def test_get_admin_elevation__none(self, client: TestClient):
        response = client.get(ENDPOINT)

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == {"elevation": "none", "expiry": None}

    def test_get_admin_elevation__temporary(self, client: TestClient, admin):
        response = client.get(ENDPOINT)

        assert response.status_code == status.HTTP_200_OK
        assert response.json()["elevation"] == "temporary"
        assert datetime.fromisoformat(response.json()["expiry"]).tzinfo is None

    def test_get_admin_elevation__permanent_wins_over_temporary(
        self, client: TestClient, admin
    ):
        AdminElevationFactory(user_id=admin.id, expiry=None)

        response = client.get(ENDPOINT)

        assert response.json() == {"elevation": "permanent", "expiry": None}


def _in_minutes(minutes: int) -> str:
    return (datetime.now(UTC) + timedelta(minutes=minutes)).isoformat()


def _privileged_role() -> Role:
    return RoleFactory(
        scope=Scope.GLOBAL, permissions=[AuthorizationAction.GLOBAL__BECOME_ADMIN]
    )


def _eligible() -> "User":
    me = UserFactory(external_id=settings.DEFAULT_USERNAME)
    GlobalRoleAssignmentFactory(identity_id=me.id, role_id=_privileged_role().id)
    return me
