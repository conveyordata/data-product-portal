from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
)
from app.abstract_data_product.input_ports.model import InputPort
from app.authorization.roles.schema import Scope
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.core.authz import Action
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.events.enums import EventEntityType, EventType
from app.events.model import Event
from app.settings import settings
from app.users.notifications.model import Notification
from tests.factories import (
    AccessModeFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetAccessModeFactory,
    TechnicalAssetOutputPortAssociationFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    UserFactory,
)
from tests.webhook_util import assert_event_in_queue

ENDPOINT = "/api/v2/identities/input_ports"
RESTRICTED = OutputPortAccessFunction.RESTRICTED


@pytest.fixture
def me(session):
    return UserFactory(external_id=settings.DEFAULT_USERNAME)


def request_access(client: TestClient, identity_ids, *output_ports, access_mode=None):
    return client.post(
        ENDPOINT,
        json={
            "consuming_identity_ids": [str(id) for id in identity_ids],
            "output_ports": [
                {
                    "output_port_id": str(output_port.id),
                    "access_mode_id": str(access_mode.id) if access_mode else None,
                }
                for output_port in output_ports
            ],
            "justification": "Quarterly forecast",
        },
    )


def input_port_of(session, output_port, identity) -> InputPort | None:
    return session.scalar(
        select(InputPort)
        .where(
            InputPort.output_port_id == output_port.id,
            InputPort.consuming_identity_id == identity.id,
        )
        .options(selectinload(InputPort.requests))
        .execution_options(populate_existing=True)
    )


def make_approver(output_port, user) -> None:
    DatasetRoleAssignmentFactory(
        user_id=user.id,
        role_id=RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
        ).id,
        output_port_id=output_port.id,
    )


class TestRequestInputPortsForIdentities:
    def test_request_input_ports_for_identities__waits_for_approval(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert response.json() == {"input_port_ids": [str(input_port.id)]}
        assert input_port.status == InputPortStatus.PENDING
        request = input_port.current_request
        assert request.decision == InputPortRequestDecision.PENDING
        assert request.requested_by_id == me.id
        assert request.justification == "Quarterly forecast"
        assert request.access_duration_type == AccessDurationType.PERMANENT

    @pytest.mark.parametrize("role_on", ["output_port", "data_product"])
    def test_request_input_ports_for_identities__approved_when_requester_may_approve(
        self, client, session, me, role_on
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        co_owner = UserFactory()
        make_approver(output_port, co_owner)
        if role_on == "output_port":
            make_approver(output_port, me)
        else:
            DataProductRoleAssignmentFactory(
                identity_id=me.id,
                data_product_id=output_port.data_product_id,
                role_id=RoleFactory(
                    scope=Scope.DATA_PRODUCT,
                    permissions=[
                        Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST
                    ],
                ).id,
            )

        with patch("app.data_products.email.send_mail") as send_mail:
            response = request_access(client, [me.id], output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.current_request.decided_by_id == me.id
        assert (
            input_port.current_request.decision_note
            == "Auto approved because the requester can approve requests for this Output Port"
        )
        send_mail.assert_not_called()

    def test_request_input_ports_for_identities__auto_approves_unrestricted(
        self, client, session, me, capture_events
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED
        )
        make_approver(output_port, UserFactory())

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.current_request.decided_by_id is None
        assert_event_in_queue("identity_input_port.event", capture_events)
        assert session.scalars(select(Notification)).all() == []

    def test_request_input_ports_for_identities__refuses_invite_only(
        self, client, session, me
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )
        make_approver(output_port, me)

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 400, response.text
        assert (
            response.json()["detail"]
            == "Only the owner can grant access to an Invite only Output Port"
        )
        assert input_port_of(session, output_port, me) is None

    def test_request_input_ports_for_identities__hides_invisible_output_port(
        self, client, me
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 404, response.text

    def test_request_input_ports_for_identities__output_port_of_hidden_data_product(
        self, client, session, me
    ):
        output_port = OutputPortFactory(
            access_function=RESTRICTED,
            data_product__visibility=DataProductVisibility.HIDDEN,
        )

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 200, response.text
        assert input_port_of(session, output_port, me).status == InputPortStatus.PENDING

    def test_request_input_ports_for_identities__refuses_invite_only_of_hidden_data_product(
        self, client, me
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE,
            data_product__visibility=DataProductVisibility.HIDDEN,
        )
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=me)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=group,
            status=InputPortStatus.APPROVED,
        )

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 400, response.text

    def test_request_input_ports_for_identities__one_refusal_requests_nothing(
        self, client, session, me
    ):
        allowed = OutputPortFactory(access_function=RESTRICTED)
        not_allowed = OutputPortFactory(access_function=RESTRICTED)
        TechnicalAssetOutputPortAssociationFactory(output_port=not_allowed)
        TechnicalAssetTypeAllowedConsumersFactory(
            allowed_consumers=AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS
        )

        response = request_access(client, [me.id], allowed, not_allowed)

        assert response.status_code == 409, response.text
        assert input_port_of(session, allowed, me) is None

    @pytest.mark.parametrize("factory", [UserFactory, GroupFactory])
    def test_request_input_ports_for_identities__refuses_anyone_else(
        self, client, session, me, factory
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        other = factory()

        response = request_access(client, [me.id, other.id], output_port)

        assert response.status_code == 403, response.text
        assert input_port_of(session, output_port, me) is None
        assert input_port_of(session, output_port, other) is None

    def test_request_input_ports_for_identities__requires_access_mode(
        self, client, session, me
    ):
        mode = AccessModeFactory()
        output_port = OutputPortFactory(access_function=RESTRICTED)
        link = TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
        TechnicalAssetAccessModeFactory(
            technical_asset_id=link.technical_asset_id, access_mode_id=mode.id
        )

        assert request_access(client, [me.id], output_port).status_code == 400
        response = request_access(client, [me.id], output_port, access_mode=mode)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.current_request.access_mode_id == mode.id

    @pytest.mark.parametrize(
        "status", [InputPortStatus.PENDING, InputPortStatus.APPROVED]
    )
    def test_request_input_ports_for_identities__skips_overlap(
        self, client, session, me, status
    ):
        overlapping = OutputPortFactory(access_function=RESTRICTED)
        InputPortFactory(
            output_port=overlapping,
            consuming_abstract_data_product=None,
            consuming_identity=me,
            status=status,
        )
        new = OutputPortFactory(access_function=RESTRICTED)

        response = request_access(client, [me.id], overlapping, new)

        assert response.status_code == 200, response.text
        assert response.json()["input_port_ids"] == [
            str(input_port_of(session, new, me).id)
        ]
        assert len(input_port_of(session, overlapping, me).requests) == 1

    def test_request_input_ports_for_identities__again_after_denial(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=me,
            status=InputPortStatus.DENIED,
            request__decision=InputPortRequestDecision.DENIED,
        )

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.status == InputPortStatus.PENDING
        assert len(input_port.requests) == 2

    def test_request_input_ports_for_identities__again_after_revoke_is_new_request(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=me,
            status=InputPortStatus.REVOKED,
            request__decision=InputPortRequestDecision.APPROVED,
            request__revoked_at=datetime.now(tz=timezone.utc),
        )

        response = request_access(client, [me.id], output_port)

        assert response.status_code == 200, response.text
        assert input_port_of(session, output_port, me).status == InputPortStatus.PENDING
        [request] = client.get("/api/v2/users/current/my_requests").json()[
            "my_requests"
        ]
        assert request["decision"] == "pending"
        assert request["input_port"]["renewal_status"] is None

    def test_request_input_ports_for_identities__records_history(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)

        request_access(client, [me.id], output_port)

        event = session.scalar(
            select(Event).where(
                Event.name == EventType.DATA_PRODUCT_DATASET_LINK_REQUESTED
            )
        )
        assert event.subject_id == output_port.id
        assert event.target_id == me.id
        assert event.target_type == EventEntityType.IDENTITY

    @patch("app.data_products.email.send_mail")
    def test_request_input_ports_for_identities__emails_approvers(
        self, send_mail, client, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        owner = UserFactory()
        make_approver(output_port, owner)

        request_access(client, [me.id], output_port)

        send_mail.assert_called_once()
        assert [r.id for r in send_mail.call_args.kwargs["recipients"]] == [owner.id]
        assert (
            f"{me.first_name} {me.last_name} wants"
            in send_mail.call_args.kwargs["subject"]
        )
