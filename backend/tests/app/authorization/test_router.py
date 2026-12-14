import uuid

import pytest
from fastapi.testclient import TestClient

from app.authorization.casbin.rules import DomainRole, Permission, ResourceRole
from app.authorization.roles.schema import Scope
from app.authorization.schema_response import AccessResponse
from app.core.authz import Action
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    ExplorationFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import seed_rules

ENDPOINT = "/api/v2/authz"


class TestAuthorizationRouter:
    def test_check_access(self, client: TestClient):
        action = Action.GLOBAL__UPDATE_CONFIGURATION
        response = client.get(f"{ENDPOINT}/access/{action}")
        assert response.status_code == 200

        access = AccessResponse(**response.json())
        assert access.allowed is False

    @pytest.mark.seeds_casbin
    def test_check_access_authorized(self, client: TestClient):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role_id = uuid.uuid4()
        resource_id = uuid.uuid4()
        action = Action.GLOBAL__DELETE_USER

        seed_rules(Permission(str(role_id), action))
        seed_rules(ResourceRole(str(user.id), str(role_id), str(resource_id)))

        response = client.get(f"{ENDPOINT}/access/{action}?resource={resource_id}")
        assert response.status_code == 200

        access = AccessResponse(**response.json())
        assert access.allowed is True

    def test_check_access_authorized_by_data_product_role(self, client: TestClient):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        output_port = OutputPortFactory(data_product=data_product)
        action = Action.OUTPUT_PORT__UPDATE_PROPERTIES
        role = RoleFactory(permissions=[action])
        DataProductRoleAssignmentFactory(
            role_id=role.id, identity_id=user.id, data_product_id=data_product.id
        )

        response = client.get(f"{ENDPOINT}/access/{action}?resource={output_port.id}")

        assert response.status_code == 200
        assert AccessResponse(**response.json()).allowed is True

    def test_check_access__authorized_by_domain_role(self, client: TestClient):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        domain = DomainFactory()
        action = Action.DOMAIN__CREATE_USER
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            role_id=RoleFactory(scope=Scope.DOMAIN, permissions=[action]).id,
        )

        response = client.get(f"{ENDPOINT}/access/{action}?resource={domain.id}")

        assert response.status_code == 200
        assert AccessResponse(**response.json()).allowed is True

    def test_check_access__owner_member_reads_invite_only_output_port(
        self, client: TestClient
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            data_product_id=data_product.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        output_port = OutputPortFactory(
            data_product=data_product, access_function=OutputPortAccessFunction.PRIVATE
        )
        action = Action.HIDDEN__OUTPUT_PORT__READ

        response = client.get(f"{ENDPOINT}/access/{action}?resource={output_port.id}")

        assert response.status_code == 200
        assert AccessResponse(**response.json()).allowed is True

    def test_check_access__ignores_a_domain_sent_by_the_client(
        self, client: TestClient
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        domain = DomainFactory()
        action = Action.DOMAIN__CREATE_USER
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            role_id=RoleFactory(scope=Scope.DOMAIN, permissions=[action]).id,
        )

        response = client.get(
            f"{ENDPOINT}/access/{action}",
            params={"resource": str(DomainFactory().id), "domain": str(domain.id)},
        )

        assert response.status_code == 200
        assert AccessResponse(**response.json()).allowed is False

    @pytest.mark.seeds_casbin
    @pytest.mark.parametrize(
        ("make_resource", "action"),
        [
            (
                lambda domain: DataProductFactory(domain=domain),
                Action.DATA_PRODUCT__UPDATE_PROPERTIES,
            ),
            (
                lambda domain: ExplorationFactory(domain=domain),
                Action.DATA_PRODUCT__UPDATE_PROPERTIES,
            ),
            (
                lambda domain: OutputPortFactory(
                    data_product=DataProductFactory(domain=domain)
                ),
                Action.OUTPUT_PORT__UPDATE_PROPERTIES,
            ),
        ],
    )
    def test_check_access__resolves_the_domain_of_the_resource(
        self, client: TestClient, make_resource, action
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        domain = DomainFactory()
        role_id = str(uuid.uuid4())
        seed_rules(
            Permission(role_id, action),
            DomainRole(str(user.id), role_id, str(domain.id)),
        )

        inside = client.get(
            f"{ENDPOINT}/access/{action}",
            params={"resource": str(make_resource(domain).id)},
        )
        outside = client.get(
            f"{ENDPOINT}/access/{action}",
            params={"resource": str(make_resource(DomainFactory()).id)},
        )

        assert AccessResponse(**inside.json()).allowed is True
        assert AccessResponse(**outside.json()).allowed is False

    @pytest.mark.seeds_casbin
    @pytest.mark.parametrize(
        ("make_resource", "action"),
        [
            (
                lambda data_product: data_product,
                Action.DATA_PRODUCT__UPDATE_PROPERTIES,
            ),
            (
                lambda data_product: OutputPortFactory(data_product=data_product),
                Action.OUTPUT_PORT__UPDATE_PROPERTIES,
            ),
        ],
    )
    def test_check_access__domain_role_does_not_reach_a_hidden_data_product(
        self, client: TestClient, make_resource, action
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        domain = DomainFactory()
        role_id = str(uuid.uuid4())
        seed_rules(
            Permission(role_id, action),
            DomainRole(str(user.id), role_id, str(domain.id)),
        )
        hidden = DataProductFactory(
            domain=domain, visibility=DataProductVisibility.HIDDEN
        )

        response = client.get(
            f"{ENDPOINT}/access/{action}",
            params={"resource": str(make_resource(hidden).id)},
        )

        assert AccessResponse(**response.json()).allowed is False
