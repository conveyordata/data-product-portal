import uuid
from datetime import date, datetime, timedelta, timezone
from unittest.mock import patch

import faker

from app.abstract_data_product.type import AbstractDataProductType
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Scope
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.domains.status import DomainStatus
from app.core.authz import Action
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.settings import settings
from tests.factories import (
    AccessDurationFactory,
    DatasetRoleAssignmentFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    GlobalRoleAssignmentFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.factories.exploration import ExplorationFactory
from tests.webhook_util import assert_event_in_queue

ROUTE = "/api/v2/explorations"


class TestExplorationRouter:
    def test_create_exploration(self, client):
        d = DomainFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )

        response = client.post(
            ROUTE,
            json={
                "name": str(uuid.uuid4()),
                "namespace": str(uuid.uuid4()),
                "domain_id": str(d.id),
                "description": faker.Faker().text(),
            },
        )
        assert response.status_code == 200, response.text

    def test_create_exploration__domain_role_on_target(
        self, client, everyone_role_permissions
    ):
        d = DomainFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=d.id,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )

        with everyone_role_permissions(permissions=[]):
            response = client.post(ROUTE, json=_exploration_payload(d.id))

        assert response.status_code == 200, response.text

    def test_create_exploration__domain_role_on_other_domain(
        self, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=DomainFactory().id,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )

        with everyone_role_permissions(permissions=[]):
            response = client.post(ROUTE, json=_exploration_payload(DomainFactory().id))

        assert response.status_code == 403

    def test_create_exploration__deleting_domain(self, client):
        d = DomainFactory(status=DomainStatus.DELETING, finalizers=["x"])
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)

        response = client.post(
            ROUTE,
            json={
                "name": str(uuid.uuid4()),
                "namespace": str(uuid.uuid4()),
                "domain_id": str(d.id),
                "description": faker.Faker().text(),
            },
        )
        assert response.status_code == 409

    def test_create_exploration_invalid_namespace(self, client):
        d = DomainFactory()
        namespace = str(uuid.uuid4())
        ExplorationFactory(namespace=namespace)

        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )

        response = client.post(
            ROUTE,
            json={
                "name": str(uuid.uuid4()),
                "namespace": namespace,
                "domain_id": str(d.id),
                "description": faker.Faker().text(),
            },
        )
        assert response.status_code == 400, response.text

    def test_create_exploration_with_input_ports(self, client):
        d = DomainFactory()
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )

        response = client.post(
            ROUTE,
            json={
                "name": str(uuid.uuid4()),
                "namespace": str(uuid.uuid4()),
                "domain_id": str(d.id),
                "description": faker.Faker().text(),
                "input_ports": {
                    "output_ports": [{"output_port_id": str(OutputPortFactory().id)}],
                    "justification": "I am your king!",
                },
            },
        )
        assert response.status_code == 200, response.text

    def test_get_explorations(self, client):
        exploration = ExplorationFactory()
        response = client.get(ROUTE)
        assert response.status_code == 200, response.text
        assert len(response.json()["explorations"]) == 1
        assert response.json()["explorations"][0]["id"] == str(exploration.id)

    def test_get_explorations_filter_assignment(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        ExplorationFactory()
        response = client.get(
            ROUTE,
            params={
                "filter_to_user_with_assigment": str(user.id),
            },
        )
        assert response.status_code == 200, response.text
        assert len(response.json()["explorations"]) == 1
        assert response.json()["explorations"][0]["id"] == str(exploration.id)

    def test_get_exploration(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        response = client.get(f"{ROUTE}/{exploration.id}")
        assert response.status_code == 200, response.text
        assert response.json()["id"] == str(exploration.id)

    def test_get_exploration_input_ports(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        ExplorationFactory()
        InputPortFactory(consuming_abstract_data_product=exploration)
        response = client.get(f"{ROUTE}/{exploration.id}/input_ports")
        assert response.status_code == 200, response.text
        assert len(response.json()["input_ports"]) == 1

    def test_request_input_ports_for_exploration(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports",
            json={
                "output_ports": [{"output_port_id": str(OutputPortFactory().id)}],
                "justification": "I am your king!",
            },
        )
        assert response.status_code == 200, response.text
        assert len(response.json()["input_port_ids"]) == 1

    def test_request_input_ports_for_exploration__no_output_ports(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports",
            json={"output_ports": [], "justification": "I am your king!"},
        )
        assert response.status_code == 422, response.text

    def test_request_input_ports_for_exploration_event(self, capture_events, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports",
            json={
                "output_ports": [{"output_port_id": str(OutputPortFactory().id)}],
                "justification": "I am your king!",
            },
        )
        assert response.status_code == 200, response.text
        assert len(response.json()["input_port_ids"]) == 1
        assert_event_in_queue("input_port.event", capture_events)

    def test_request_input_ports_for_exploration_does_not_exist(self, client):
        response = client.post(
            f"{ROUTE}/{uuid.uuid4()}/input_ports",
            json={
                "output_ports": [{"output_port_id": str(OutputPortFactory().id)}],
                "justification": "I am your king!",
            },
        )
        assert response.status_code == 404, response.text

    def test_request_input_ports_for_exploration_not_owner(self, client):
        exploration = ExplorationFactory()
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports",
            json={
                "output_ports": [{"output_port_id": str(OutputPortFactory().id)}],
                "justification": "I am your king!",
            },
        )
        assert response.status_code == 403, response.text

    @patch("app.data_products.email.send_mail")
    def test_request_input_ports_for_exploration__emails_the_approvers(
        self, send_mail, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        approver = self._approver_of(output_port)

        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports",
            json={
                "output_ports": [{"output_port_id": str(output_port.id)}],
                "justification": "Quarterly forecast",
            },
        )

        assert response.status_code == 200, response.text
        send_mail.assert_called_once()
        assert [r.email for r in send_mail.call_args.kwargs["recipients"]] == [
            approver.email
        ]

    @patch("app.data_products.email.send_mail")
    def test_renew_input_port_for_exploration__emails_the_approvers(
        self, send_mail, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED,
            exploration_access_duration_type=AccessDurationType.TIME_BOUND,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.EXPLORATION,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=15,
        )
        InputPortFactory(
            consuming_abstract_data_product=exploration,
            output_port=output_port,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__valid_until=date.today() + timedelta(days=10),
        )
        approver = self._approver_of(output_port)

        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{output_port.id}/renew",
        )

        assert response.status_code == 200, response.text
        send_mail.assert_called_once()
        assert [r.email for r in send_mail.call_args.kwargs["recipients"]] == [
            approver.email
        ]

    @staticmethod
    def _approver_of(output_port):
        approver = UserFactory()
        DatasetRoleAssignmentFactory(
            user_id=approver.id,
            output_port_id=output_port.id,
            role_id=RoleFactory(
                scope=Scope.DATASET,
                permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
            ).id,
        )
        return approver

    def test_renew_input_port_for_exploration(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        ds = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED,
            exploration_access_duration_type=AccessDurationType.TIME_BOUND,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.EXPLORATION,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=15,
        )
        input_port = InputPortFactory(
            consuming_abstract_data_product=exploration,
            output_port=ds,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__valid_until=date.today() + timedelta(days=10),
        )

        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{ds.id}/renew",
        )
        assert response.status_code == 200, response.text
        assert response.json()["input_port_id"] == str(input_port.id)

    def test_renew_input_port_for_exploration__not_owner(self, client):
        exploration = ExplorationFactory()
        input_port = InputPortFactory(consuming_abstract_data_product=exploration)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}/renew",
        )
        assert response.status_code == 403, response.text

    def test_renew_input_port_for_exploration__no_existing_link(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{OutputPortFactory().id}/renew",
        )
        assert response.status_code == 404, response.text

    def test_revoke_input_port_for_exploration(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        input_port = InputPortFactory(consuming_abstract_data_product=exploration)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}/revoke",
        )
        assert response.status_code == 200, response.text

    def test_revoke_input_port_for_exploration__not_owner(self, client):
        exploration = ExplorationFactory()
        input_port = InputPortFactory(consuming_abstract_data_product=exploration)
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}/revoke",
        )
        assert response.status_code == 403, response.text

    def test_cancel_input_port_for_exploration(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        input_port = InputPortFactory(
            consuming_abstract_data_product=exploration,
            status=DecisionStatus.PENDING,
        )
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}/cancel",
        )
        assert response.status_code == 200, response.text

    def test_cancel_input_port_for_exploration__not_owner(self, client):
        exploration = ExplorationFactory()
        input_port = InputPortFactory(
            consuming_abstract_data_product=exploration,
            status=DecisionStatus.PENDING,
        )
        response = client.post(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}/cancel",
        )
        assert response.status_code == 403, response.text

    def test_remove_input_port_for_exploration_hard_deletes_regardless_of_status(
        self, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        input_port = InputPortFactory(
            consuming_abstract_data_product=exploration,
            status=DecisionStatus.APPROVED,
        )
        response = client.delete(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}",
        )
        assert response.status_code == 200, response.text

        get_response = client.get(f"{ROUTE}/{exploration.id}/input_ports")
        assert get_response.json()["input_ports"] == []

    def test_remove_input_port_for_exploration__not_owner(self, client):
        exploration = ExplorationFactory()
        input_port = InputPortFactory(
            consuming_abstract_data_product=exploration,
            status=DecisionStatus.APPROVED,
        )
        response = client.delete(
            f"{ROUTE}/{exploration.id}/input_ports/{input_port.output_port.id}",
        )
        assert response.status_code == 403, response.text

    def test_delete_exploration(self, client, everyone_role_permissions):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        with everyone_role_permissions(permissions=[]):
            response = client.delete(f"{ROUTE}/{exploration.id}")
        assert response.status_code == 200, response.text

    def test_delete_exploration_not_owner_with_create_permission_returns_403(
        self, client
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=UserFactory())
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
        response = client.delete(f"{ROUTE}/{exploration.id}")
        assert response.status_code == 403, response.text

    def test_delete_exploration__admin_deletes_exploration_of_deactivated_owner(
        self, client, admin
    ):
        owner = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        exploration_id = ExplorationFactory(owner=owner).id
        response = client.delete(f"{ROUTE}/{exploration_id}")
        assert response.status_code == 200, response.text
        assert client.get(f"{ROUTE}/{exploration_id}").status_code == 404

    def test_delete_exploration__admin_gets_404_for_unknown_exploration(
        self, client, admin
    ):
        response = client.delete(f"{ROUTE}/{uuid.uuid4()}")
        assert response.status_code == 404, response.text

    def test_remove_input_port_for_exploration__admin_who_is_not_owner_returns_403(
        self, client, admin
    ):
        exploration = ExplorationFactory(owner=UserFactory())
        response = client.delete(f"{ROUTE}/{exploration.id}/input_ports/{uuid.uuid4()}")
        assert response.status_code == 403, response.text

    def test_delete_exploration_with_finalizers_returns_202(
        self, client, everyone_role_permissions
    ):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user, finalizers=["some-system"])
        with everyone_role_permissions(permissions=[]):
            response = client.delete(f"{ROUTE}/{exploration.id}")
        assert response.status_code == 202, response.text

    def test_add_finalizer_to_exploration(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(owner=user)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__MANAGE_FINALIZERS],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.post(
            f"{ROUTE}/{exploration.id}/finalizers",
            json={"finalizer": "my-system"},
        )
        assert response.status_code == 200, response.text

    def test_add_finalizer_to_exploration_not_owner(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        other_user = UserFactory()
        exploration = ExplorationFactory(owner=other_user)
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
        response = client.post(
            f"{ROUTE}/{exploration.id}/finalizers",
            json={"finalizer": "my-system"},
        )
        assert response.status_code == 403, response.text

    def test_remove_finalizer_from_exploration_triggers_deletion(self, client):
        """Removing the last finalizer from a DELETING exploration deletes it."""
        from app.data_products.status import AbstractDataProductStatus

        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(
            owner=user,
            finalizers=["last-one"],
            status=AbstractDataProductStatus.DELETING.value,
        )
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__MANAGE_FINALIZERS],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.delete(f"{ROUTE}/{exploration.id}/finalizers/last-one")
        assert response.status_code == 200, response.text
        assert client.get(f"{ROUTE}/{exploration.id}").status_code == 404

    def test_remove_finalizer_from_exploration_not_last(self, client):
        """Removing a non-last finalizer keeps the exploration alive."""
        from app.data_products.status import AbstractDataProductStatus

        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        exploration = ExplorationFactory(
            owner=user,
            finalizers=["a", "b"],
            status=AbstractDataProductStatus.DELETING.value,
        )
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.GLOBAL__MANAGE_FINALIZERS],
        )
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=role.id,
        )
        response = client.delete(f"{ROUTE}/{exploration.id}/finalizers/a")
        assert response.status_code == 200, response.text
        assert client.get(f"{ROUTE}/{exploration.id}").status_code == 200

    def test_remove_finalizer_from_exploration_not_owner(self, client):
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)
        other_user = UserFactory()
        exploration = ExplorationFactory(owner=other_user, finalizers=["my-system"])
        role = RoleFactory(
            scope=Scope.GLOBAL,
            permissions=[Action.DOMAIN__CREATE_EXPLORATION],
        )
        GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)
        response = client.delete(f"{ROUTE}/{exploration.id}/finalizers/my-system")
        assert response.status_code == 403, response.text


def _exploration_payload(domain_id):
    return {
        "name": str(uuid.uuid4()),
        "namespace": str(uuid.uuid4()),
        "domain_id": str(domain_id),
        "description": faker.Faker().text(),
    }
