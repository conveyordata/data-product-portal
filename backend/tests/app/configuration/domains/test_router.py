from uuid import uuid4

import pytest
from sqlalchemy import select

from app.authorization.casbin.rules import DomainRole
from app.authorization.roles.schema import Scope
from app.configuration.domains.status import DomainStatus
from app.core.authz import Action
from app.data_products.model import DataProduct as DataProductModel
from app.data_products.model import DataProductEnvironment, DataProductVisibility
from app.database.database import UNFILTERED
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    EnvironmentFactory,
    ExplorationFactory,
    GlobalRoleAssignmentFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import holds
from tests.webhook_util import assert_event_in_queue

ENDPOINT = "/api/v2/configuration/domains"


@pytest.fixture
def configuration_manager():
    user = UserFactory(external_id=settings.DEFAULT_USERNAME)
    role = RoleFactory(
        scope=Scope.GLOBAL, permissions=[Action.GLOBAL__UPDATE_CONFIGURATION]
    )
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
    return user


@pytest.fixture
def domain_payload():
    return {
        "name": "Test Domain",
        "namespace": "test-domain",
        "description": "Test Description",
    }


class TestDomainsRouter:
    @pytest.mark.usefixtures("admin")
    def test_create_domain(self, domain_payload, client):
        response = self.create_domain(client, domain_payload)
        assert response.status_code == 200
        assert "id" in response.json()

    @pytest.mark.usefixtures("admin")
    def test_create_domain__emits_event(self, domain_payload, client, capture_events):
        response = self.create_domain(client, domain_payload)
        assert response.status_code == 200
        assert_event_in_queue("domain.event", capture_events)

    @pytest.mark.usefixtures("admin")
    def test_create_domain__duplicate_namespace(self, domain_payload, client):
        DomainFactory(namespace=domain_payload["namespace"])
        response = self.create_domain(client, domain_payload)
        assert response.status_code == 400

    @pytest.mark.usefixtures("admin")
    def test_create_domain__dots_only_namespace(self, domain_payload, client):
        domain_payload["namespace"] = ".."
        response = self.create_domain(client, domain_payload)
        assert response.status_code == 400

    @pytest.mark.usefixtures("admin")
    def test_create_domain__invalid_namespace(self, domain_payload, client):
        domain_payload["namespace"] = "Invalid Namespace!"
        response = self.create_domain(client, domain_payload)
        assert response.status_code == 400

    def test_get_domains(self, client):
        domain = DomainFactory()
        ExplorationFactory(domain=domain)
        DataProductFactory(domain=domain)
        domains = self.get_domains(client)
        assert domains.status_code == 200
        assert len(domains.json()["domains"]) == 1
        assert domains.json()["domains"][0]["abstract_data_product_count"] == 2

    def test_get_domains__action_lists_allowed_domains_only(
        self, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        allowed = DomainFactory()
        DomainFactory()
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=allowed.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        with everyone_role_permissions(permissions=[]):
            response = self.get_domains(client, Action.DOMAIN__CREATE_DATA_PRODUCT)

        assert response.status_code == 200, response.text
        assert [d["id"] for d in response.json()["domains"]] == [str(allowed.id)]

    def test_get_domains__action_leaves_out_deleting_domains(
        self, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["x"])
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            permissions=[Action.DOMAIN__CREATE_DATA_PRODUCT],
        )

        with everyone_role_permissions(permissions=[]):
            response = self.get_domains(client, Action.DOMAIN__CREATE_DATA_PRODUCT)

        assert response.json()["domains"] == []

    @pytest.mark.usefixtures("admin")
    def test_get_domains__action_lists_every_domain_for_admin(
        self, client, everyone_role_permissions
    ):
        DomainFactory()
        DomainFactory()

        with everyone_role_permissions(permissions=[]):
            response = self.get_domains(client, Action.DOMAIN__CREATE_EXPLORATION)

        assert len(response.json()["domains"]) == 2

    def test_get_domains__non_domain_action(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)

        response = self.get_domains(client, Action.GLOBAL__UPDATE_CONFIGURATION)

        assert response.status_code == 400

    def test_get_domain(self, client):
        domain = DomainFactory()
        response = self.get_domain(client, domain.id)
        assert response.status_code == 200
        assert response.json()["id"] == str(domain.id)
        assert response.json()["namespace"] == domain.namespace
        assert response.json()["status"] == DomainStatus.ACTIVE
        assert response.json()["finalizers"] == []
        assert "environments" not in response.json()

    @pytest.mark.usefixtures("admin")
    def test_update_domain(self, client):
        domain = DomainFactory()
        update_payload = {"name": "update", "description": "update"}
        response = self.update_domain(client, update_payload, domain.id)
        assert response.status_code == 200
        assert response.json()["id"] == str(domain.id)

    @pytest.mark.usefixtures("admin")
    def test_update_domain__emits_event(self, client, capture_events):
        domain = DomainFactory()
        update_payload = {"name": "update", "description": "update"}
        response = self.update_domain(client, update_payload, domain.id)
        assert response.status_code == 200
        assert_event_in_queue("domain.event", capture_events)

    @pytest.mark.usefixtures("admin")
    def test_update_domain__namespace_is_immutable(self, client):
        domain = DomainFactory(namespace="original")
        update_payload = {"name": "update", "description": "update", "namespace": "new"}
        response = self.update_domain(client, update_payload, domain.id)
        assert response.status_code == 200
        assert self.get_domain(client, domain.id).json()["namespace"] == "original"

    @pytest.mark.usefixtures("admin")
    def test_update_domain__deleting(self, client):
        domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["x"])
        update_payload = {"name": "update", "description": "update"}
        response = self.update_domain(client, update_payload, domain.id)
        assert response.status_code == 409

    @pytest.mark.usefixtures("admin")
    def test_update_domain__preserves_data_product_environments(self, client):
        environment = EnvironmentFactory()
        domain = DomainFactory()
        product = DataProductFactory(
            domain=domain,
            environments=[DataProductEnvironment(environment=environment)],
        )
        before = self.get_data_product_environments(client, product.id)
        update_payload = {
            "name": "update",
            "description": "update",
        }
        response = self.update_domain(client, update_payload, domain.id)
        assert response.status_code == 200

        assert self.get_data_product_environments(client, product.id) == before

    @pytest.mark.usefixtures("admin")
    def test_remove_domain(self, client):
        domain = DomainFactory()
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 200

    @pytest.mark.usefixtures("admin")
    def test_remove_domain__emits_event(self, client, capture_events):
        domain = DomainFactory()
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 200
        assert_event_in_queue("domain.event", capture_events)

    @pytest.mark.usefixtures("admin")
    def test_remove_domain__removes_its_role_assignments(self, client, capture_events):
        domain = DomainFactory()
        user = UserFactory()
        role = RoleFactory(scope=Scope.DOMAIN)
        DomainRoleAssignmentFactory(
            domain_id=domain.id, identity_id=user.id, role_id=role.id
        )

        response = self.remove_domain(client, domain.id)

        assert response.status_code == 200, response.text
        assert not holds(DomainRole(str(user.id), str(role.id), str(domain.id)))
        assert client.get(
            "/api/v2/authz/role_assignments/domain", params={"role_id": str(role.id)}
        ).json() == {"role_assignments": []}
        assert_event_in_queue("domain_role_assignment.event", capture_events)

    @pytest.mark.usefixtures("admin")
    def test_remove_domain_coupled_data_product(self, client):
        domain = DomainFactory()
        DataProductFactory(domain=domain)
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 400

    @pytest.mark.usefixtures("configuration_manager")
    def test_remove_domain__hidden_data_product_blocks_non_admin(self, client):
        domain = DomainFactory(finalizers=["provisioner"])
        DataProductFactory(domain=domain, visibility=DataProductVisibility.HIDDEN)
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 400
        assert self.get_domain(client, domain.id).json()["status"] == (
            DomainStatus.ACTIVE
        )

    @pytest.mark.usefixtures("configuration_manager")
    def test_get_domains__counts_hidden_data_products_for_non_admin(self, client):
        domain = DomainFactory()
        DataProductFactory(domain=domain, visibility=DataProductVisibility.HIDDEN)
        response = self.get_domains(client)
        assert response.json()["domains"][0]["abstract_data_product_count"] == 1

    @pytest.mark.usefixtures("configuration_manager")
    def test_migrate_domains__moves_hidden_data_products_for_non_admin(
        self, client, session
    ):
        domain = DomainFactory()
        new_domain = DomainFactory()
        data_product = DataProductFactory(
            domain=domain, visibility=DataProductVisibility.HIDDEN
        )
        response = self.migrate_domains(client, domain.id, new_domain.id)
        assert response.status_code == 200
        assert (
            session.scalar(
                select(DataProductModel.domain_id).where(
                    DataProductModel.id == data_product.id
                ),
                execution_options=UNFILTERED,
            )
            == new_domain.id
        )

    @pytest.mark.usefixtures("admin")
    def test_remove_domain__with_finalizers_marks_deleting(self, client):
        domain = DomainFactory(finalizers=["provisioner"])
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 202
        domain_response = self.get_domain(client, domain.id).json()
        assert domain_response["status"] == DomainStatus.DELETING
        assert domain_response["finalizers"] == ["provisioner"]

    @pytest.mark.usefixtures("admin")
    def test_remove_domain__with_finalizers_and_data_product(self, client):
        domain = DomainFactory(finalizers=["provisioner"])
        DataProductFactory(domain=domain)
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 400
        assert self.get_domain(client, domain.id).json()["status"] == (
            DomainStatus.ACTIVE
        )

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer__last_one_after_delete_request_deletes_domain(
        self, client, capture_events
    ):
        domain = DomainFactory(finalizers=["provisioner"])
        assert self.remove_domain(client, domain.id).status_code == 202
        response = self.remove_finalizer(client, domain.id, "provisioner")
        assert response.status_code == 200
        assert self.get_domain(client, domain.id).status_code == 404
        assert_event_in_queue("domain.event", capture_events)

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer__last_one_on_already_deleting_domain_deletes_it(
        self, client
    ):
        domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["provisioner"])
        response = self.remove_finalizer(client, domain.id, "provisioner")
        assert response.status_code == 200
        assert self.get_domain(client, domain.id).status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer__not_deleting_keeps_domain(self, client):
        domain = DomainFactory(finalizers=["a", "b"])
        response = self.remove_finalizer(client, domain.id, "a")
        assert response.status_code == 200
        assert self.get_domain(client, domain.id).json()["finalizers"] == ["b"]

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer__unknown(self, client):
        domain = DomainFactory()
        response = self.remove_finalizer(client, domain.id, "unknown")
        assert response.status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_add_finalizer__idempotent(self, client):
        domain = DomainFactory()
        assert self.add_finalizer(client, domain.id, "provisioner").status_code == 200
        assert self.add_finalizer(client, domain.id, "provisioner").status_code == 200
        assert self.get_domain(client, domain.id).json()["finalizers"] == [
            "provisioner"
        ]

    @pytest.mark.usefixtures("admin")
    def test_add_finalizer__unknown_domain(self, client):
        response = self.add_finalizer(client, uuid4(), "provisioner")
        assert response.status_code == 404

    @pytest.mark.usefixtures("admin")
    def test_remove_finalizer__unknown_domain(self, client):
        response = self.remove_finalizer(client, uuid4(), "provisioner")
        assert response.status_code == 404

    @pytest.mark.parametrize(
        "finalizer", ["", "   ", "team/provisioner", ".", "..", " cleanup", "cleanup "]
    )
    @pytest.mark.usefixtures("admin")
    def test_add_finalizer__rejects_names_that_cannot_be_removed(
        self, client, finalizer
    ):
        domain = DomainFactory()
        response = self.add_finalizer(client, domain.id, finalizer)
        assert response.status_code == 422
        assert self.get_domain(client, domain.id).json()["finalizers"] == []

    @pytest.mark.usefixtures("admin")
    def test_add_finalizer__deleting(self, client):
        domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["a"])
        response = self.add_finalizer(client, domain.id, "b")
        assert response.status_code == 409

    def test_add_finalizer__requires_permission(self, client):
        domain = DomainFactory()
        response = self.add_finalizer(client, domain.id, "provisioner")
        assert response.status_code == 403

    def test_remove_finalizer__requires_permission(self, client):
        domain = DomainFactory(finalizers=["provisioner"])
        response = self.remove_finalizer(client, domain.id, "provisioner")
        assert response.status_code == 403

    @pytest.mark.usefixtures("admin")
    def test_migrate_domains__to_deleting_domain(self, client):
        domain = DomainFactory()
        new_domain = DomainFactory(status=DomainStatus.DELETING, finalizers=["a"])
        DataProductFactory(domain=domain)
        response = self.migrate_domains(client, domain.id, new_domain.id)
        assert response.status_code == 409

    @pytest.mark.usefixtures("admin")
    def test_migrate_domains(self, client):
        domain = DomainFactory()
        new_domain = DomainFactory()
        environment = EnvironmentFactory()
        data_product = DataProductFactory(
            domain=domain,
            environments=[DataProductEnvironment(environment=environment)],
        )
        before = self.get_data_product_environments(client, data_product.id)
        exploration = ExplorationFactory(domain=domain)
        response = self.migrate_domains(client, domain.id, new_domain.id)
        assert response.status_code == 200
        assert data_product.domain.id == new_domain.id
        assert exploration.domain.id == new_domain.id
        assert self.get_data_product_environments(client, data_product.id) == before

    def test_create_domain_admin_only(self, domain_payload, client):
        response = self.create_domain(client, domain_payload)
        assert response.status_code == 403

    def test_update_domain_admin_only(self, client):
        domain = DomainFactory()
        update_payload = {"name": "update", "description": "update"}
        response = self.update_domain(client, update_payload, domain.id)
        assert response.status_code == 403

    def test_remove_domain_admin_only(self, client):
        domain = DomainFactory()
        response = self.remove_domain(client, domain.id)
        assert response.status_code == 403

    def test_migrate_domains_admin_only(self, client):
        domain = DomainFactory()
        new_domain = DomainFactory()
        response = self.migrate_domains(client, domain.id, new_domain.id)
        assert response.status_code == 403

    @staticmethod
    def get_data_product_environments(client, data_product_id):
        response = client.get(f"/api/v2/data_products/{data_product_id}")
        assert response.status_code == 200, response.text
        return response.json()["environments"]

    @staticmethod
    def create_domain(client, payload):
        return client.post(ENDPOINT, json=payload)

    @staticmethod
    def get_domain(client, domain_id):
        return client.get(f"{ENDPOINT}/{domain_id}")

    @staticmethod
    def update_domain(client, payload, domain_id):
        return client.put(f"{ENDPOINT}/{domain_id}", json=payload)

    @staticmethod
    def remove_domain(client, domain_id):
        return client.delete(f"{ENDPOINT}/{domain_id}")

    @staticmethod
    def add_finalizer(client, domain_id, finalizer):
        return client.post(
            f"{ENDPOINT}/{domain_id}/finalizers", json={"finalizer": finalizer}
        )

    @staticmethod
    def remove_finalizer(client, domain_id, finalizer):
        return client.delete(f"{ENDPOINT}/{domain_id}/finalizers/{finalizer}")

    @staticmethod
    def get_domains(client, action=None):
        params = {} if action is None else {"action": int(action)}
        return client.get(ENDPOINT, params=params)

    @staticmethod
    def migrate_domains(client, from_id, to_id):
        return client.put(f"{ENDPOINT}/migrate/{from_id}/{to_id}")
