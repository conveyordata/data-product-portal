from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.input_ports.model import InputPort
from app.authorization.roles.schema import Scope
from app.configuration.access_durations.enums import AccessDurationType
from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.core.authz import Action, Authorization
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.events.enums import EventEntityType, EventType
from app.events.model import Event
from app.mcp.search import get_consuming_products
from app.settings import settings
from app.shared.model import utc_today
from app.users.notifications.model import Notification
from tests.access_duration_util import set_identity_duration
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DatasetRoleAssignmentFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetOutputPortAssociationFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    UserFactory,
)
from tests.factories.machine_user import MachineUserFactory
from tests.session_util import as_user, recorded_selects
from tests.webhook_util import assert_event_in_queue

ENDPOINT = "/api/v2/data_products/{}/output_ports/{}/input_ports"
RESTRICTED = OutputPortAccessFunction.RESTRICTED


def approver(output_port, user=None):
    user = user or UserFactory(external_id=settings.DEFAULT_USERNAME)
    DatasetRoleAssignmentFactory(
        user_id=user.id,
        role_id=RoleFactory(
            scope=Scope.DATASET,
            permissions=[
                Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST,
                Action.OUTPUT_PORT__REVOKE_DATAPRODUCT_ACCESS,
            ],
        ).id,
        output_port_id=output_port.id,
    )
    return user


def grant(client: TestClient, output_port, body: dict):
    return client.post(
        f"{ENDPOINT.format(output_port.data_product_id, output_port.id)}/grant",
        json={"justification": "Weekly sales review", **body},
    )


def revoke(client: TestClient, output_port, body: dict):
    return client.post(
        f"{ENDPOINT.format(output_port.data_product_id, output_port.id)}/revoke",
        json=body,
    )


def identity_input_port(session, output_port, identity_id) -> InputPort:
    return session.scalar(
        select(InputPort)
        .where(
            InputPort.output_port_id == output_port.id,
            InputPort.consuming_identity_id == identity_id,
        )
        .options(selectinload(InputPort.requests))
    )


def restrict(output_port, allowed_consumers: AllowedConsumers) -> None:
    TechnicalAssetOutputPortAssociationFactory(output_port=output_port)
    TechnicalAssetTypeAllowedConsumersFactory(allowed_consumers=allowed_consumers)


def pending_request_for(output_port, identity, requested_by=None) -> InputPort:
    return InputPortFactory(
        output_port=output_port,
        consuming_abstract_data_product=None,
        consuming_identity=identity,
        request__requested_by=requested_by or identity,
        status=InputPortStatus.PENDING,
    )


def expiring_access(output_port, identity, requested_by) -> InputPort:
    return InputPortFactory(
        output_port=output_port,
        consuming_abstract_data_product=None,
        consuming_identity=identity,
        status=InputPortStatus.APPROVED,
        request__requested_by=requested_by,
        request__justification="Weekly sales review",
        request__valid_until=utc_today() + timedelta(days=5),
    )


def renew(client: TestClient, output_port, identity):
    return client.post(
        f"{ENDPOINT.format(output_port.data_product_id, output_port.id)}/renew",
        json={"consuming_identity_id": str(identity.id)},
    )


def decide(client: TestClient, decision: str, output_port, user, note="Because"):
    return client.post(
        f"/api/v2/data_products/{output_port.data_product_id}/output_ports/{output_port.id}/input_ports/{decision}",
        json={"consuming_identity_id": str(user.id), "decision_note": note},
    )


def notified(session, event_type: EventType) -> set:
    return set(
        session.scalars(
            select(Notification.user_id).join(Event).where(Event.name == event_type)
        )
    )


class TestGrantToIdentity:
    @pytest.mark.parametrize("factory", [UserFactory, GroupFactory])
    def test_grant_output_port_access__grants_user_or_group(
        self, client, session, capture_events, factory
    ):
        output_port = OutputPortFactory()
        actor = approver(output_port)
        identity = factory()

        response = grant(
            client, output_port, {"consuming_identity_id": str(identity.id)}
        )

        assert response.status_code == 200, response.text
        input_port = identity_input_port(session, output_port, identity.id)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.consuming_abstract_data_product_id is None
        request = input_port.current_request
        assert request.requested_by_id == actor.id
        assert request.decided_by_id == actor.id
        assert request.justification == "Weekly sales review"
        assert request.access_duration_type == AccessDurationType.PERMANENT
        assert request.valid_until is None
        assert_event_in_queue("input_port.event", capture_events)

    def test_grant_output_port_access__uses_duration_for_users_and_groups(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        set_identity_duration(session, days=30)

        response = grant(client, output_port, {"consuming_identity_id": str(lisa.id)})

        assert response.status_code == 200, response.text
        request = identity_input_port(session, output_port, lisa.id).current_request
        assert request.access_duration_type == AccessDurationType.TIME_BOUND
        assert request.valid_until == utc_today() + timedelta(days=30)

    def test_grant_output_port_access__on_output_port_of_hidden_data_product(
        self, client, session
    ):
        output_port = OutputPortFactory(
            data_product=DataProductFactory(visibility=DataProductVisibility.HIDDEN)
        )
        approver(output_port)
        user = UserFactory()

        response = grant(client, output_port, {"consuming_identity_id": str(user.id)})

        assert response.status_code == 200, response.text
        assert identity_input_port(session, output_port, user.id).status == (
            InputPortStatus.APPROVED
        )

    def test_grant_output_port_access__event_has_no_data_product_consumer(
        self, client, session, capture_events
    ):
        output_port = OutputPortFactory()
        approver(output_port)
        group = GroupFactory()

        grant(client, output_port, {"consuming_identity_id": str(group.id)})

        event = next(
            e
            for e in capture_events.captured_events
            if e.event_type() == "input_port.event"
        )
        assert event.id == identity_input_port(session, output_port, group.id).id
        assert event.consuming_abstract_data_product_id is None
        assert event.consuming_abstract_data_product_type is None
        assert event.producing_data_product_id == output_port.data_product_id

    def test_grant_output_port_access__refuses_machine_user(self, client, session):
        output_port = OutputPortFactory()
        approver(output_port)
        machine_user = MachineUserFactory()

        response = grant(
            client, output_port, {"consuming_identity_id": str(machine_user.id)}
        )

        assert response.status_code == 400, response.text
        assert (
            response.json()["detail"] == "Machine users consume through a Data Product"
        )
        assert identity_input_port(session, output_port, machine_user.id) is None

    def test_grant_output_port_access__refuses_deactivated_user(self, client, session):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))

        response = grant(client, output_port, {"consuming_identity_id": str(user.id)})

        assert response.status_code == 400, response.text
        assert response.json()["detail"] == "User is deactivated"
        assert identity_input_port(session, output_port, user.id) is None

    def test_input_port__one_link_per_identity_and_output_port(self, session):
        output_port = OutputPortFactory()
        group = GroupFactory()
        session.add(InputPort(output_port=output_port, consuming_identity=group))
        session.flush()

        session.add(InputPort(output_port=output_port, consuming_identity=group))
        with pytest.raises(
            IntegrityError, match="uq_input_ports_identity_per_output_port"
        ):
            session.flush()
        session.rollback()

    @pytest.mark.parametrize("both", [True, False])
    def test_grant_output_port_access__requires_exactly_one_consumer(
        self, client, both
    ):
        output_port = OutputPortFactory()
        approver(output_port)
        body = (
            {
                "consuming_identity_id": str(UserFactory().id),
                "consuming_abstract_data_product_id": str(output_port.data_product_id),
            }
            if both
            else {}
        )

        response = grant(client, output_port, body)

        assert response.status_code == 422, response.text

    def test_grant_output_port_access__refuses_when_identities_not_allowed(
        self, client, session
    ):
        output_port = OutputPortFactory()
        approver(output_port)
        restrict(output_port, AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS)
        user = UserFactory()

        response = grant(client, output_port, {"consuming_identity_id": str(user.id)})

        assert response.status_code == 409, response.text
        assert identity_input_port(session, output_port, user.id) is None

    def test_grant_output_port_access__allows_identity_only_output_port(self, client):
        output_port = OutputPortFactory()
        approver(output_port)
        restrict(output_port, AllowedConsumers.IDENTITIES)

        response = grant(
            client, output_port, {"consuming_identity_id": str(UserFactory().id)}
        )

        assert response.status_code == 200, response.text

    def test_grant_output_port_access__refuses_existing_active_grant(self, client):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory()
        grant(client, output_port, {"consuming_identity_id": str(user.id)})

        response = grant(client, output_port, {"consuming_identity_id": str(user.id)})

        assert response.status_code == 400, response.text

    def test_grant_output_port_access__regrants_after_revoke(self, client, session):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory()
        grant(client, output_port, {"consuming_identity_id": str(user.id)})
        revoke(client, output_port, {"consuming_identity_id": str(user.id)})

        response = grant(client, output_port, {"consuming_identity_id": str(user.id)})

        assert response.status_code == 200, response.text
        input_port = identity_input_port(session, output_port, user.id)
        assert input_port.status == InputPortStatus.APPROVED
        assert len(input_port.requests) == 2

    def test_grant_output_port_access__records_history_and_notifies_output_port_team_and_user(
        self, client, session
    ):
        output_port = OutputPortFactory()
        approver(output_port)
        co_owner = UserFactory()
        DatasetRoleAssignmentFactory(
            user_id=co_owner.id,
            role_id=RoleFactory(
                scope=Scope.DATASET,
                permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
            ).id,
            output_port_id=output_port.id,
        )
        user = UserFactory()

        grant(client, output_port, {"consuming_identity_id": str(user.id)})

        event = session.scalar(
            select(Event).where(
                Event.name == EventType.DATA_PRODUCT_DATASET_LINK_APPROVED
            )
        )
        assert event.target_id == user.id
        assert event.target_type == EventEntityType.IDENTITY
        assert set(session.scalars(select(Notification.user_id))) == {
            co_owner.id,
            user.id,
        }

    def test_grant_output_port_access__notifies_group_members(self, client, session):
        output_port = OutputPortFactory()
        approver(output_port)
        group = GroupFactory()
        member = UserFactory()
        GroupMembershipFactory(group=group, member=member)

        grant(client, output_port, {"consuming_identity_id": str(group.id)})

        assert set(session.scalars(select(Notification.user_id))) == {member.id}

    def test_grant_output_port_access__does_not_notify_owner_granting_themselves(
        self, client, session
    ):
        output_port = OutputPortFactory()
        owner = approver(output_port)

        response = grant(client, output_port, {"consuming_identity_id": str(owner.id)})

        assert response.status_code == 200, response.text
        assert session.scalars(select(Notification.user_id)).all() == []

    @pytest.mark.parametrize("factory", [UserFactory, GroupFactory])
    def test_get_user_requests__shows_grants_to_identities(self, client, factory):
        output_port = OutputPortFactory()
        approver(output_port)
        identity = factory()
        grant(client, output_port, {"consuming_identity_id": str(identity.id)})

        response = client.get("/api/v2/users/current/my_requests")

        assert response.status_code == 200, response.text
        [request] = response.json()["my_requests"]
        assert request["decision"] == "approved"
        assert request["input_port"]["consuming_identity_id"] == str(identity.id)


class TestRenewForIdentity:
    def test_renew_output_port_as_input_port__renews_group(self, client, session):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        me = approver(output_port)
        requester, member = UserFactory.create_batch(2)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=member)
        expiring_access(output_port, group, requester)
        set_identity_duration(session, days=60)

        response = renew(client, output_port, group)

        assert response.status_code == 200, response.text
        input_port = identity_input_port(session, output_port, group.id)
        assert input_port.status == InputPortStatus.APPROVED
        request = input_port.latest_request
        assert len(input_port.requests) == 2
        assert request.justification == "Weekly sales review"
        assert request.requested_by_id == requester.id
        assert request.decided_by_id == me.id
        assert request.valid_until == utc_today() + timedelta(days=60)
        assert notified(session, EventType.DATA_PRODUCT_DATASET_LINK_APPROVED) == {
            requester.id,
            member.id,
        }

    def test_renew_output_port_as_input_port__refuses_permanent_access(self, client):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        grant(client, output_port, {"consuming_identity_id": str(lisa.id)})

        response = renew(client, output_port, lisa)

        assert response.status_code == 400, response.text
        assert "permanent" in response.json()["detail"]

    def test_renew_output_port_as_input_port__refuses_pending_request(self, client):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        pending_request_for(output_port, lisa)

        response = renew(client, output_port, lisa)

        assert response.status_code == 400, response.text
        assert "already pending" in response.json()["detail"]

    def test_renew_output_port_as_input_port__refuses_deactivated_user(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        expiring_access(output_port, lisa, lisa)

        response = renew(client, output_port, lisa)

        assert response.status_code == 400, response.text
        assert len(identity_input_port(session, output_port, lisa.id).requests) == 1

    def test_renew_output_port_as_input_port__refuses_when_users_no_longer_allowed(
        self, client
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        expiring_access(output_port, lisa, lisa)
        restrict(output_port, AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS)

        response = renew(client, output_port, lisa)

        assert response.status_code == 409, response.text

    def test_renew_output_port_as_input_port__requires_approver(self, client):
        UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory(access_function=RESTRICTED)
        lisa = UserFactory()
        expiring_access(output_port, lisa, lisa)

        assert renew(client, output_port, lisa).status_code == 403


class TestRevokeFromIdentity:
    def test_revoke_output_port_as_input_port__revokes_identity(
        self, client, session, capture_events
    ):
        output_port = OutputPortFactory()
        approver(output_port)
        group = GroupFactory()
        grant(client, output_port, {"consuming_identity_id": str(group.id)})
        capture_events.captured_events.clear()

        response = revoke(client, output_port, {"consuming_identity_id": str(group.id)})

        assert response.status_code == 200, response.text
        input_port = identity_input_port(session, output_port, group.id)
        assert input_port.status == InputPortStatus.REVOKED
        assert_event_in_queue("input_port.event", capture_events)
        event = session.scalar(
            select(Event).where(
                Event.name == EventType.DATA_PRODUCT_DATASET_LINK_REVOKED
            )
        )
        assert event.target_id == group.id
        assert event.target_type == EventEntityType.IDENTITY

    def test_revoke_output_port_as_input_port__notifies_user(self, client, session):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory()
        grant(client, output_port, {"consuming_identity_id": str(user.id)})

        revoke(client, output_port, {"consuming_identity_id": str(user.id)})

        revoked = session.scalar(
            select(Event).where(
                Event.name == EventType.DATA_PRODUCT_DATASET_LINK_REVOKED
            )
        )
        assert set(
            session.scalars(
                select(Notification.user_id).where(Notification.event_id == revoked.id)
            )
        ) == {user.id}

    def test_revoke_output_port_as_input_port__requires_exactly_one_consumer(
        self, client
    ):
        output_port = OutputPortFactory()
        approver(output_port)

        response = revoke(client, output_port, {})

        assert response.status_code == 422, response.text

    def test_revoke_output_port_as_input_port__unknown_identity(self, client):
        output_port = OutputPortFactory()
        approver(output_port)

        response = revoke(
            client, output_port, {"consuming_identity_id": str(UserFactory().id)}
        )

        assert response.status_code == 404, response.text


class TestListIdentityConsumers:
    def test_get_input_ports_for_output_port__includes_users_and_groups(self, client):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory()
        group = GroupFactory()
        grant(client, output_port, {"consuming_identity_id": str(user.id)})
        grant(client, output_port, {"consuming_identity_id": str(group.id)})

        response = client.get(
            f"{ENDPOINT.format(output_port.data_product_id, output_port.id)}/"
        )

        assert response.status_code == 200, response.text
        consumers = {
            item["consuming_identity_id"]: item["consuming_identity"]
            for item in response.json()["input_ports"]
        }
        assert consumers[str(user.id)]["type"] == "user"
        assert consumers[str(user.id)]["email"] == user.email
        assert consumers[str(group.id)]["type"] == "group"
        assert consumers[str(group.id)]["display_name"] == group.display_name
        assert all(
            item["consuming_abstract_data_product_id"] is None
            for item in response.json()["input_ports"]
        )

    def test_get_input_ports_for_output_port__tells_consumer_type(self, client):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory()
        grant(client, output_port, {"consuming_identity_id": str(user.id)})
        data_product = DataProductFactory()
        InputPortFactory(
            output_port=output_port, consuming_abstract_data_product=data_product
        )

        response = client.get(
            f"{ENDPOINT.format(output_port.data_product_id, output_port.id)}/"
        )

        assert response.status_code == 200, response.text
        assert {
            item["consuming_identity_id"]
            or item["consuming_abstract_data_product_id"]: item["consumer_type"]
            for item in response.json()["input_ports"]
        } == {
            str(user.id): "identity",
            str(data_product.id): "abstract_data_product",
        }

    def test_get_input_ports_for_output_port__query_count_is_constant(
        self, client, session
    ):
        output_port = OutputPortFactory()
        approver(output_port)

        def add_grants(n: int) -> None:
            for _ in range(n):
                for identity in (UserFactory(), GroupFactory()):
                    InputPortFactory(
                        output_port=output_port,
                        consuming_abstract_data_product=None,
                        consuming_identity=identity,
                        status=InputPortStatus.APPROVED,
                    )

        def count_queries() -> int:
            session.expire_all()
            with recorded_selects() as queries:
                response = client.get(
                    f"{ENDPOINT.format(output_port.data_product_id, output_port.id)}/"
                )
            assert response.status_code == 200, response.text
            return len(queries)

        add_grants(1)
        count_queries()
        baseline = count_queries()
        add_grants(4)

        assert count_queries() == baseline


class TestDeleteGroupWithAccess:
    def test_delete_group__removes_its_input_ports_and_sends_event(
        self, client, session, capture_events
    ):
        output_port = OutputPortFactory()
        actor = approver(output_port)
        AdminElevationFactory(user_id=actor.id)
        group_id = GroupFactory().id
        grant(client, output_port, {"consuming_identity_id": str(group_id)})
        capture_events.captured_events.clear()

        response = client.delete(f"/api/v2/groups/{group_id}")

        assert response.status_code == 204, response.text
        session.expire_all()
        assert identity_input_port(session, output_port, group_id) is None
        assert_event_in_queue("input_port.event", capture_events)

    @pytest.mark.parametrize("batch", [False, True])
    def test_delete_group__with_grant_on_output_port_caller_cannot_see(
        self, client, session, capture_events, batch
    ):
        manager = UserFactory(external_id=settings.DEFAULT_USERNAME)
        GlobalRoleAssignmentFactory(
            identity_id=manager.id,
            role_id=RoleFactory(
                scope=Scope.GLOBAL, permissions=[Action.GLOBAL__DELETE_GROUP]
            ).id,
        )
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )
        group = GroupFactory()
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=group,
            status=InputPortStatus.APPROVED,
        )

        if batch:
            response = client.request(
                "DELETE", "/api/v2/groups/batch", json={"ids": [str(group.id)]}
            )
        else:
            response = client.delete(f"/api/v2/groups/{group.id}")

        assert response.status_code == 204, response.text
        assert_event_in_queue("input_port.event", capture_events)


class TestSurfacesWithoutIdentities:
    def test_get_output_port_graph_data__leaves_out_identities(self, client):
        output_port = OutputPortFactory()
        approver(output_port)
        user = UserFactory()
        grant(client, output_port, {"consuming_identity_id": str(user.id)})

        response = client.get(
            f"/api/v2/data_products/{output_port.data_product_id}/output_ports/{output_port.id}/graph"
        )

        assert response.status_code == 200, response.text
        assert str(user.id) not in response.text

    def test_create_output_port_announcement__skips_identity_consumers(
        self, client, session
    ):
        output_port = OutputPortFactory()
        actor = approver(output_port)
        DatasetRoleAssignmentFactory(
            user_id=actor.id,
            role_id=RoleFactory(
                scope=Scope.DATASET,
                permissions=[Action.OUTPUT_PORT__UPDATE_PROPERTIES],
            ).id,
            output_port_id=output_port.id,
        )
        grant(client, output_port, {"consuming_identity_id": str(UserFactory().id)})

        response = client.post(
            f"/api/v2/data_products/{output_port.data_product_id}/output_ports/{output_port.id}/announcements",
            json={
                "type": "action_needed",
                "title": "Schema change",
                "message": "Column renamed",
            },
        )

        assert response.status_code == 200, response.text

    def test_get_consuming_products__leaves_out_identities(self, client, session):
        output_port = OutputPortFactory()
        actor = approver(output_port)
        grant(client, output_port, {"consuming_identity_id": str(UserFactory().id)})

        with as_user(session, actor.id):
            result = get_consuming_products(
                str(output_port.id), str(output_port.data_product_id), db=session
            )

        assert result["consuming_data_products"] == []


class TestInviteOnlyVisibilityForIdentities:
    @pytest.mark.parametrize("via_group", [False, True])
    def test_grant_output_port_access_to_identity__grantee_can_read_invite_only_output_port(
        self, session, via_group
    ):
        user = UserFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE
        )
        grantee = user
        if via_group:
            grantee = GroupFactory()
            GroupMembershipFactory(group=grantee, member=user)
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=None,
            consuming_identity=grantee,
            status=InputPortStatus.APPROVED,
        )

        assert Authorization(session).has_access(
            act=Action.HIDDEN__OUTPUT_PORT__READ,
            dom=str(output_port.data_product.domain_id),
            obj=str(output_port.id),
            parent=str(output_port.data_product_id),
            sub=str(user.id),
        )


class TestDecideOnIdentityRequest:
    def test_approve_output_port_as_input_port__gives_user_access(
        self, client, session, capture_events
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        me = approver(output_port)
        co_owner = UserFactory()
        approver(output_port, co_owner)
        lisa = UserFactory()
        pending_request_for(output_port, lisa)
        capture_events.captured_events.clear()

        response = decide(client, "approve", output_port, lisa, "Welcome")

        assert response.status_code == 200, response.text
        input_port = identity_input_port(session, output_port, lisa.id)
        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.current_request.decided_by_id == me.id
        assert input_port.current_request.decision_note == "Welcome"
        assert_event_in_queue("input_port.event", capture_events)
        assert notified(session, EventType.DATA_PRODUCT_DATASET_LINK_APPROVED) == {
            lisa.id,
            co_owner.id,
        }

    def test_approve_output_port_as_input_port__refuses_when_users_no_longer_allowed(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        pending_request_for(output_port, lisa)
        restrict(output_port, AllowedConsumers.DATA_PRODUCTS_AND_EXPLORATIONS)

        response = decide(client, "approve", output_port, lisa)

        assert response.status_code == 409, response.text
        assert (
            identity_input_port(session, output_port, lisa.id).status
            == InputPortStatus.PENDING
        )

    def test_approve_output_port_as_input_port__refuses_deactivated_user(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        pending_request_for(output_port, lisa)

        response = decide(client, "approve", output_port, lisa)

        assert response.status_code == 400, response.text
        assert (
            identity_input_port(session, output_port, lisa.id).status
            == InputPortStatus.PENDING
        )

    def test_deny_output_port_as_input_port__denies_and_notifies_user(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        pending_request_for(output_port, lisa)

        response = decide(client, "deny", output_port, lisa, "Use the report")

        assert response.status_code == 200, response.text
        input_port = identity_input_port(session, output_port, lisa.id)
        assert input_port.status == InputPortStatus.DENIED
        assert input_port.current_request.decision_note == "Use the report"
        assert notified(session, EventType.DATA_PRODUCT_DATASET_LINK_DENIED) == {
            lisa.id
        }

    def test_approve_output_port_as_input_port__notifies_requester_and_group_members(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        co_owner, requester, member = UserFactory.create_batch(3)
        approver(output_port, co_owner)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=member)
        pending_request_for(output_port, group, requested_by=requester)

        response = decide(client, "approve", output_port, group)

        assert response.status_code == 200, response.text
        assert notified(session, EventType.DATA_PRODUCT_DATASET_LINK_APPROVED) == {
            co_owner.id,
            requester.id,
            member.id,
        }

    def test_deny_output_port_as_input_port__notifies_requester_not_group_members(
        self, client, session
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        co_owner, requester, member = UserFactory.create_batch(3)
        approver(output_port, co_owner)
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=member)
        pending_request_for(output_port, group, requested_by=requester)

        response = decide(client, "deny", output_port, group)

        assert response.status_code == 200, response.text
        assert notified(session, EventType.DATA_PRODUCT_DATASET_LINK_DENIED) == {
            co_owner.id,
            requester.id,
        }

    @pytest.mark.parametrize("decision", ["approve", "deny"])
    def test_approve_or_deny_output_port_as_input_port__without_pending_request(
        self, client, decision
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        approver(output_port)
        lisa = UserFactory()
        pending_request_for(output_port, lisa)
        decide(client, "deny", output_port, lisa)

        assert decide(client, decision, output_port, lisa).status_code == 400

    @pytest.mark.parametrize("decision", ["approve", "deny"])
    def test_approve_or_deny_output_port_as_input_port__requires_approver(
        self, client, session, decision
    ):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory(access_function=RESTRICTED)
        pending_request_for(output_port, me)

        assert decide(client, decision, output_port, me).status_code == 403
        assert (
            identity_input_port(session, output_port, me.id).status
            == InputPortStatus.PENDING
        )

    @pytest.mark.parametrize("decision", ["approve", "deny"])
    def test_approve_or_deny_output_port_as_input_port__requires_exactly_one_consumer(
        self, client, decision
    ):
        output_port = OutputPortFactory(access_function=RESTRICTED)
        me = approver(output_port)
        url = f"/api/v2/data_products/{output_port.data_product_id}/output_ports/{output_port.id}/input_ports/{decision}"

        neither = client.post(url, json={"decision_note": "x"})
        both = client.post(
            url,
            json={
                "decision_note": "x",
                "consuming_identity_id": str(me.id),
                "consuming_data_product_id": str(output_port.data_product_id),
            },
        )

        assert neither.status_code == both.status_code == 422


class TestIdentityRequestLists:
    def test_get_user_requests__shows_own_request(self, client):
        me = UserFactory(external_id=settings.DEFAULT_USERNAME)
        output_port = OutputPortFactory(access_function=RESTRICTED)
        client.post(
            f"/api/v2/users/{me.id}/input_ports",
            json={
                "output_ports": [{"output_port_id": str(output_port.id)}],
                "justification": "Quarterly forecast",
            },
        )

        response = client.get("/api/v2/users/current/my_requests")

        assert response.status_code == 200, response.text
        [request] = response.json()["my_requests"]
        assert request["decision"] == "pending"
        assert request["input_port"]["output_port_id"] == str(output_port.id)
        assert request["input_port"]["consuming_abstract_data_product"] is None
        assert request["input_port"]["consumer_type"] == "identity"
        assert request["input_port"]["consuming_identity"]["type"] == "user"
        assert request["input_port"]["consuming_identity"]["email"] == me.email

    def test_get_user_pending_actions__shows_request_to_approver_only(self, client):
        mine = OutputPortFactory(access_function=RESTRICTED)
        approver(mine)
        lisa = UserFactory()
        pending_request_for(mine, lisa)
        pending_request_for(OutputPortFactory(access_function=RESTRICTED), lisa)

        response = client.get("/api/v2/users/current/pending_actions")

        assert response.status_code == 200, response.text
        [action] = response.json()["pending_actions"]
        assert action["input_port"]["output_port_id"] == str(mine.id)
        assert action["input_port"]["consuming_identity_id"] == str(lisa.id)
        assert action["input_port"]["consuming_identity"]["email"] == lisa.email
