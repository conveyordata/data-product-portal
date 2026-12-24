from unittest.mock import patch

import pytest
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
)
from app.abstract_data_product.input_ports.model import InputPort
from app.authorization.roles.schema import Scope
from app.configuration.access_durations.enums import AccessDurationType
from app.core.authz import Action
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.settings import settings
from app.shared.model import utc_today
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    ExplorationFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)

APPROVE = Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST


@pytest.fixture
def me(session):
    return UserFactory(external_id=settings.DEFAULT_USERNAME)


def give_role(user, data_product_id, permissions) -> None:
    DataProductRoleAssignmentFactory(
        identity_id=user.id,
        data_product_id=data_product_id,
        role_id=RoleFactory(scope=Scope.DATA_PRODUCT, permissions=permissions).id,
    )


def give_output_port_role(user, output_port) -> None:
    DatasetRoleAssignmentFactory(
        user_id=user.id,
        output_port_id=output_port.id,
        role_id=RoleFactory(scope=Scope.DATASET, permissions=[APPROVE]).id,
    )


def consumer_of(kind: str, user):
    if kind == "explorations":
        return ExplorationFactory(owner=user)
    data_product = DataProductFactory()
    give_role(
        user,
        data_product.id,
        [
            Action.DATA_PRODUCT__REQUEST_OUTPUT_PORT_ACCESS,
            Action.DATA_PRODUCT__REVOKE_OUTPUT_PORT_ACCESS,
        ],
    )
    return data_product


def request_access(client, kind: str, consumer, output_port):
    return client.post(
        f"/api/v2/{kind}/{consumer.id}/input_ports",
        json={
            "output_ports": [{"output_port_id": str(output_port.id)}],
            "justification": "Quarterly forecast",
        },
    )


def input_port_of(session, output_port) -> InputPort:
    return session.scalars(
        select(InputPort)
        .where(InputPort.output_port_id == output_port.id)
        .options(selectinload(InputPort.requests))
        .execution_options(populate_existing=True)
    ).one()


class TestAutoApprove:
    @pytest.mark.parametrize("kind", ["data_products", "explorations"])
    @pytest.mark.parametrize("role_on", ["output_port", "data_product"])
    def test_request_input_ports__approved_when_requester_may_approve(
        self, client, session, me, kind, role_on
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        co_owner = UserFactory()
        give_output_port_role(co_owner, output_port)
        if role_on == "output_port":
            give_output_port_role(me, output_port)
        else:
            give_role(me, output_port.data_product_id, [APPROVE])

        with patch("app.data_products.email.send_mail") as send_mail:
            response = request_access(client, kind, consumer_of(kind, me), output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port)
        assert input_port.status == InputPortStatus.APPROVED
        request = input_port.current_request
        assert request.decided_by_id == me.id
        assert (
            request.decision_note
            == "Auto approved because the requester can approve requests for this Output Port"
        )
        send_mail.assert_not_called()

    @pytest.mark.parametrize("kind", ["data_products", "explorations"])
    def test_request_input_ports__waits_when_requester_may_not_approve(
        self, client, session, me, kind
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        give_output_port_role(me, OutputPortFactory())
        give_output_port_role(UserFactory(), output_port)

        response = request_access(client, kind, consumer_of(kind, me), output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port)
        assert input_port.status == InputPortStatus.PENDING
        assert input_port.current_request.decision == InputPortRequestDecision.PENDING

    def test_request_input_ports__waits_when_requester_is_only_admin(
        self, client, session, me
    ):
        AdminElevationFactory(user_id=me.id)
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )

        response = request_access(
            client, "data_products", DataProductFactory(), output_port
        )

        assert response.status_code == 200, response.text
        assert input_port_of(session, output_port).status == InputPortStatus.PENDING

    def test_renew_input_port__approved_when_requester_may_approve(
        self, client, session, me
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        give_output_port_role(me, output_port)
        consumer = consumer_of("data_products", me)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=consumer,
            request__requested_by=me,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=5,
            request__valid_from=utc_today(),
            request__valid_until=utc_today(),
            status=InputPortStatus.APPROVED,
        )

        response = client.post(
            f"/api/v2/data_products/{consumer.id}/input_ports/{output_port.id}/renew"
        )

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port)
        assert input_port.pending_request is None
        assert input_port.active_grant.valid_until is None
