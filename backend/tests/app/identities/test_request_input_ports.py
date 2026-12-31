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
from app.data_products.status import AbstractDataProductStatus
from app.events.enums import EventEntityType, EventType
from app.events.model import Event
from app.settings import settings
from app.users.notifications.model import Notification
from tests.factories import (
    AccessModeFactory,
    DataProductFactory,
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

RESTRICTED = OutputPortAccessFunction.RESTRICTED


@pytest.fixture
def me(session):
    return UserFactory(external_id=settings.DEFAULT_USERNAME)


def request_access(
    client: TestClient, identity_id, *output_ports, access_mode=None, kind="users"
):
    return client.post(
        f"/api/v2/{kind}/{identity_id}/input_ports",
        json={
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


class TestRequestInputPortsForUser:
    def test_request_input_ports_for_user__waits_for_approval(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)

        response = request_access(client, me.id, output_port)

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
    def test_request_input_ports_for_user__approved_when_requester_may_approve(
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
            response = request_access(client, me.id, output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.current_request.decided_by_id == me.id
        assert (
            input_port.current_request.decision_note
            == "Auto approved because the requester can approve requests for this Output Port"
        )
        send_mail.assert_not_called()

    def test_request_input_ports_for_user__auto_approves_unrestricted(
        self, client, session, me, capture_events
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED
        )
        make_approver(output_port, UserFactory())

        response = request_access(client, me.id, output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.current_request.decided_by_id is None
        assert_event_in_queue("input_port.event", capture_events)
        assert session.scalars(select(Notification)).all() == []

    def test_request_input_ports_for_user__refuses_invite_only(
        self, client, session, me
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )
        make_approver(output_port, me)

        response = request_access(client, me.id, output_port)

        assert response.status_code == 400, response.text
        assert (
            response.json()["detail"]
            == "Only the owner can grant access to an Invite only Output Port"
        )
        assert input_port_of(session, output_port, me) is None

    def test_request_input_ports_for_user__hides_invisible_output_port(
        self, client, me
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )

        response = request_access(client, me.id, output_port)

        assert response.status_code == 404, response.text

    @pytest.mark.parametrize(
        "status", [AbstractDataProductStatus.ACTIVE, AbstractDataProductStatus.DELETING]
    )
    def test_request_input_ports_for_user__refuses_invite_only_of_hidden_data_product(
        self, client, me, status
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE,
            data_product__visibility=DataProductVisibility.HIDDEN,
            data_product__status=status,
        )
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=me)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=group,
            status=InputPortStatus.APPROVED,
        )

        response = request_access(client, me.id, output_port)

        assert response.status_code == 400, response.text
        assert "Invite only" in response.json()["detail"]

    def test_request_input_ports_for_user__one_refusal_requests_nothing(
        self, client, session, me
    ):
        allowed = OutputPortFactory(access_function=RESTRICTED)
        not_allowed = OutputPortFactory(access_function=RESTRICTED)
        TechnicalAssetOutputPortAssociationFactory(output_port=not_allowed)
        TechnicalAssetTypeAllowedConsumersFactory(
            allowed_consumers=AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS
        )

        response = request_access(client, me.id, allowed, not_allowed)

        assert response.status_code == 409, response.text
        assert input_port_of(session, allowed, me) is None

    @pytest.mark.parametrize(
        ("factory", "kind"), [(UserFactory, "users"), (GroupFactory, "groups")]
    )
    def test_request_input_ports_for_user__for_someone_else(
        self, client, session, me, factory, kind
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        other = factory()

        response = request_access(client, other.id, output_port, kind=kind)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, other)
        assert input_port.status == InputPortStatus.PENDING
        assert input_port.current_request.requested_by_id == me.id
        assert input_port_of(session, output_port, me) is None

    def test_request_input_ports_for_user__approves_for_others_when_requester_may_approve(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        make_approver(output_port, me)
        other = UserFactory()

        response = request_access(client, other.id, output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, other)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.current_request.decided_by_id == me.id

    @pytest.mark.usefixtures("me")
    def test_request_input_ports_for_user__refuses_deactivated_user(self, client):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        deactivated = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = request_access(client, deactivated.id, output_port)

        assert response.status_code == 400, response.text
        assert response.json()["detail"] == "User is deactivated"

    @pytest.mark.usefixtures("me")
    def test_request_input_ports_for_user__notifies_only_user_requested_for(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        make_approver(output_port, UserFactory())
        other = UserFactory()

        request_access(client, other.id, output_port)

        assert session.scalars(select(Notification.user_id)).all() == [other.id]

    @pytest.mark.usefixtures("me")
    def test_request_input_ports_for_user__does_not_notify_members_of_pending_group(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=UserFactory())

        response = request_access(client, group.id, output_port, kind="groups")

        assert response.status_code == 200, response.text
        assert session.scalars(select(Notification.user_id)).all() == []

    @pytest.mark.usefixtures("me")
    def test_request_input_ports_for_user__notifies_group_members_when_auto_approved(
        self, client, session
    ):
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED
        )
        make_approver(output_port, UserFactory())
        group = GroupFactory()
        member = UserFactory()
        GroupMembershipFactory(group=group, member=member)

        request_access(client, group.id, output_port, kind="groups")

        assert session.scalars(select(Notification.user_id)).all() == [member.id]

    @pytest.mark.usefixtures("me")
    @patch("app.data_products.email.send_mail")
    def test_request_input_ports_for_user__emails_approvers_about_group(
        self, send_mail, client
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        make_approver(output_port, UserFactory())
        group = GroupFactory(display_name="Analysts")

        request_access(client, group.id, output_port, kind="groups")

        send_mail.assert_called_once()
        assert "Analysts wants" in send_mail.call_args.kwargs["subject"]
        assert send_mail.call_args.kwargs["action"].headers[0] == "Group"

    @pytest.mark.parametrize(
        ("factory", "kind"), [(UserFactory, "users"), (GroupFactory, "groups")]
    )
    def test_get_user_requests__shows_requests_for_others(
        self, client, me, factory, kind
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        other = factory()
        request_access(client, other.id, output_port, kind=kind)

        [request] = client.get("/api/v2/users/current/my_requests").json()[
            "my_requests"
        ]

        assert request["input_port"]["consuming_identity_id"] == str(other.id)
        assert request["requested_by"]["id"] == str(me.id)

    @pytest.mark.usefixtures("me")
    def test_request_input_ports_for_user__does_not_find_a_group(self, client, session):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        group = GroupFactory()

        response = request_access(client, group.id, output_port)

        assert response.status_code == 404, response.text
        assert input_port_of(session, output_port, group) is None

    def test_request_input_ports_for_user__requires_access_mode(
        self, client, session, me
    ):
        mode = AccessModeFactory()
        output_port = OutputPortFactory(access_function=RESTRICTED)
        link = TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
        TechnicalAssetAccessModeFactory(
            technical_asset_id=link.technical_asset_id, access_mode_id=mode.id
        )

        assert request_access(client, me.id, output_port).status_code == 400
        response = request_access(client, me.id, output_port, access_mode=mode)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.current_request.access_mode_id == mode.id

    @pytest.mark.parametrize(
        "status", [InputPortStatus.PENDING, InputPortStatus.APPROVED]
    )
    def test_request_input_ports_for_user__refuses_overlap(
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

        response = request_access(client, me.id, new, overlapping)

        assert response.status_code == 400, response.text
        assert "already has access to" in response.json()["detail"]
        assert input_port_of(session, new, me) is None
        assert len(input_port_of(session, overlapping, me).requests) == 1

    def test_request_input_ports_for_user__again_after_denial(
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

        response = request_access(client, me.id, output_port)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, me)
        assert input_port.status == InputPortStatus.PENDING
        assert len(input_port.requests) == 2

    def test_request_input_ports_for_user__again_after_revoke_is_renewal(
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

        response = request_access(client, me.id, output_port)

        assert response.status_code == 200, response.text
        assert input_port_of(session, output_port, me).status == InputPortStatus.REVOKED
        [request] = client.get("/api/v2/users/current/my_requests").json()[
            "my_requests"
        ]
        assert request["decision"] == "pending"
        assert request["input_port"]["renewal_status"] == "pending"

    def test_request_input_ports_for_user__records_history(self, client, session, me):
        output_port = OutputPortFactory(access_function=RESTRICTED)

        request_access(client, me.id, output_port)

        event = session.scalar(
            select(Event).where(
                Event.name == EventType.DATA_PRODUCT_DATASET_LINK_REQUESTED
            )
        )
        assert event.subject_id == output_port.id
        assert event.target_id == me.id
        assert event.target_type == EventEntityType.IDENTITY

    @patch("app.data_products.email.send_mail")
    def test_request_input_ports_for_user__emails_approvers(
        self, send_mail, client, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        owner = UserFactory()
        make_approver(output_port, owner)

        request_access(client, me.id, output_port)

        send_mail.assert_called_once()
        assert [r.id for r in send_mail.call_args.kwargs["recipients"]] == [owner.id]
        assert (
            f"{me.first_name} {me.last_name} wants"
            in send_mail.call_args.kwargs["subject"]
        )


class TestGetInputPortsForIdentity:
    def test_get_input_ports__only_their_own(self, client, me):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        identities = [
            ("users", me, "pending"),
            ("users", UserFactory(), "approved"),
            ("groups", GroupFactory(), "denied"),
        ]
        for _, identity, status in identities:
            InputPortFactory(
                output_port=output_port,
                consuming_abstract_data_product=None,
                consuming_identity=identity,
                status=InputPortStatus(status),
            )
        InputPortFactory(output_port=output_port)

        for kind, identity, status in identities:
            response = client.get(f"/api/v2/{kind}/{identity.id}/input_ports")

            assert response.status_code == 200, response.text
            [input_port] = response.json()["input_ports"]
            assert input_port["output_port_id"] == str(output_port.id)
            assert input_port["status"] == status

    @pytest.mark.usefixtures("me")
    def test_get_input_ports__hides_invisible_output_port(self, client):
        colleague = UserFactory()
        InputPortFactory(
            output_port=OutputPortFactory(
                access_function=OutputPortAccessFunction.PRIVATE
            ),
            consuming_abstract_data_product=None,
            consuming_identity=colleague,
            status=InputPortStatus.APPROVED,
        )

        response = client.get(f"/api/v2/users/{colleague.id}/input_ports")

        assert response.status_code == 200, response.text
        assert response.json()["input_ports"] == []

    @pytest.mark.usefixtures("me")
    def test_get_input_ports_for_user__does_not_find_a_group(self, client):
        response = client.get(f"/api/v2/users/{GroupFactory().id}/input_ports")

        assert response.status_code == 404, response.text

    @pytest.mark.usefixtures("me")
    def test_get_input_ports_for_group__does_not_find_a_user(self, client):
        response = client.get(f"/api/v2/groups/{UserFactory().id}/input_ports")

        assert response.status_code == 404, response.text


def cancel_request(client: TestClient, identity_id, output_port, kind="users"):
    return client.post(
        f"/api/v2/{kind}/{identity_id}/input_ports/{output_port.id}/cancel"
    )


class TestCancelInputPortForIdentity:
    @pytest.mark.parametrize(
        ("kind", "identity_factory"), [("users", UserFactory), ("groups", GroupFactory)]
    )
    def test_cancel_input_port__requester_can_cancel_and_request_again(
        self, client, session, me, capture_events, kind, identity_factory
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        identity = identity_factory()
        request_access(client, identity.id, output_port, kind=kind)
        capture_events.captured_events.clear()

        response = cancel_request(client, identity.id, output_port, kind=kind)

        assert response.status_code == 200, response.text
        input_port = input_port_of(session, output_port, identity)
        assert response.json() == {"input_port_id": str(input_port.id)}
        assert input_port.status == InputPortStatus.CANCELLED
        assert input_port.latest_request.decision == InputPortRequestDecision.CANCELLED
        assert input_port.latest_request.decided_by_id == me.id
        event = session.scalar(
            select(Event).where(
                Event.name == EventType.DATA_PRODUCT_DATASET_LINK_CANCELLED
            )
        )
        assert event.subject_id == output_port.id
        assert event.target_id == identity.id
        assert event.target_type == EventEntityType.IDENTITY
        assert_event_in_queue("input_port.event", capture_events)
        again = request_access(client, identity.id, output_port, kind=kind)
        assert again.status_code == 200, again.text

    @pytest.mark.usefixtures("me")
    def test_cancel_input_port__notifies_user_requested_for(self, client, session):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        other = UserFactory()
        request_access(client, other.id, output_port)

        cancel_request(client, other.id, output_port)

        cancelled = session.scalars(
            select(Notification.user_id)
            .join(Notification.event)
            .where(Event.name == EventType.DATA_PRODUCT_DATASET_LINK_CANCELLED)
        ).all()
        assert cancelled == [other.id]

    def test_cancel_input_port__refuses_request_made_by_someone_else(
        self, client, session, me
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=me,
            status=InputPortStatus.PENDING,
        )

        response = cancel_request(client, me.id, output_port)

        assert response.status_code == 403, response.text
        assert input_port_of(session, output_port, me).status == InputPortStatus.PENDING

    def test_cancel_input_port__refuses_approved_request(self, client, session, me):
        output_port = OutputPortFactory()
        request_access(client, me.id, output_port)

        response = cancel_request(client, me.id, output_port)

        assert response.status_code == 403, response.text
        assert (
            input_port_of(session, output_port, me).status == InputPortStatus.APPROVED
        )

    def test_cancel_input_port__on_invisible_output_port(self, client, me):
        output_port = OutputPortFactory(
            data_product=DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        )
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=me,
            status=InputPortStatus.PENDING,
            request__requested_by=me,
        )

        response = cancel_request(client, me.id, output_port)

        assert response.status_code == 200, response.text
