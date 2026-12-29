import uuid
from datetime import date, datetime, timedelta, timezone

import pytest
from fastapi import HTTPException
from sqlalchemy import select

from app.abstract_data_product.input_ports.enums import (
    InputPortRequestDecision,
    InputPortStatus,
)
from app.abstract_data_product.input_ports.model import InputPort, InputPortRequest
from app.abstract_data_product.schema_request import (
    RequestInputPortsForAbstractDataProductRequestItem,
)
from app.abstract_data_product.service import AbstractDataProductService
from app.abstract_data_product.type import AbstractDataProductType
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Scope
from app.configuration.access_durations.enums import AccessDurationType
from app.core.authz import Action
from app.data_products.model import DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.status import AbstractDataProductStatus
from app.settings import settings
from app.users.model import User
from tests.factories import (
    AccessDurationFactory,
    AccessModeFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DatasetRoleAssignmentFactory,
    ExplorationFactory,
    InputPortFactory,
    InputPortRequestFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
    TechnicalAssetTypeAllowedConsumersFactory,
    UserFactory,
)
from tests.session_util import as_user


def _requests_for(input_port_id, session):
    return session.scalars(
        select(InputPortRequest).where(InputPortRequest.input_port_id == input_port_id)
    ).all()


def _request_for(input_port, session):
    return session.scalars(
        select(InputPortRequest).where(InputPortRequest.input_port_id == input_port.id)
    ).one()


class TestRequestInputPortsDuration:
    def test_request_input_ports__time_bound_data_product_port_sets_window(
        self, session
    ):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
            data_product_access_duration_type=AccessDurationType.TIME_BOUND,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.DATA_PRODUCT,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
        )

        [ip] = AbstractDataProductService(session).request_input_ports(
            dp.id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=port.id
                )
            ],
            "need access",
            actor=actor,
        )

        req = _request_for(ip, session)
        assert req.access_duration_type == AccessDurationType.TIME_BOUND
        assert req.requested_duration_days == 30
        assert req.valid_until == datetime.now(timezone.utc).date() + timedelta(days=30)

    def test_request_input_ports__private_output_port_no_access(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        with (
            pytest.raises(HTTPException) as exc_info,
            as_user(session, UserFactory().id),
        ):
            AbstractDataProductService(session).request_input_ports(
                dp.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=port.id
                    )
                ],
                "need access",
                actor=actor,
            )

        assert exc_info.value.status_code == 404

    def test_request_input_ports__permanent_port_has_no_window(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.UNRESTRICTED)

        [ip] = AbstractDataProductService(session).request_input_ports(
            dp.id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=port.id
                )
            ],
            "need access",
            actor=actor,
        )

        req = _request_for(ip, session)
        assert req.access_duration_type == AccessDurationType.PERMANENT
        assert req.requested_duration_days is None
        assert req.valid_until is None

    def test_request_input_ports__exploration_uses_exploration_duration_type(
        self, session
    ):
        actor = UserFactory()
        exploration = ExplorationFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
            exploration_access_duration_type=AccessDurationType.TIME_BOUND,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.EXPLORATION,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=15,
        )

        [ip] = AbstractDataProductService(session).request_input_ports(
            exploration.id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=port.id
                )
            ],
            "need access",
            actor=actor,
        )

        req = _request_for(ip, session)
        assert req.access_duration_type == AccessDurationType.TIME_BOUND
        assert req.requested_duration_days == 15

    def test_request_input_ports__time_bound_without_policy_row_errors(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
            data_product_access_duration_type=AccessDurationType.TIME_BOUND,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).request_input_ports(
                dp.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=port.id
                    )
                ],
                "need access",
                actor=actor,
            )
        assert exc.value.status_code == 500

    @pytest.mark.parametrize(
        "status",
        [DecisionStatus.PENDING, DecisionStatus.APPROVED, DecisionStatus.DENIED],
    )
    def test_request_input_ports__fails_when_link_already_exists(self, status, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=status,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).request_input_ports(
                dp.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=port.id
                    )
                ],
                "again",
                actor=actor,
            )
        assert exc.value.status_code == 400
        assert len(_requests_for(link.id, session)) == 1

    def test_request_input_ports__access_mode(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
        )
        access_mode = AccessModeFactory(name="a name")
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(access_modes=[access_mode]),
            output_port=port,
        )

        [ip] = AbstractDataProductService(session).request_input_ports(
            dp.id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=port.id, access_mode_id=access_mode.id
                )
            ],
            "need access",
            actor=actor,
        )
        assert ip.latest_request.access_mode_id == access_mode.id

    def test_request_input_ports__access_mode_required(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
        )
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(
                access_modes=[AccessModeFactory(name="a name")]
            ),
            output_port=port,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).request_input_ports(
                dp.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=port.id
                    )
                ],
                "need access",
                actor=actor,
            )

        assert exc.value.status_code == 400

    def test_request_input_ports__access_mode_does_not_exist(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
        )
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(
                access_modes=[AccessModeFactory(name="a name")]
            ),
            output_port=port,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).request_input_ports(
                dp.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=port.id, access_mode_id=uuid.uuid4()
                    )
                ],
                "need access",
                actor=actor,
            )

        assert exc.value.status_code == 400

    def test_request_input_ports__access_mode_from_any_linked_technical_asset(
        self, session
    ):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
        )
        first_mode = AccessModeFactory(name="first mode")
        second_mode = AccessModeFactory(name="second mode")
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(access_modes=[first_mode]),
            output_port=port,
        )
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(access_modes=[second_mode]),
            output_port=port,
        )

        [ip] = AbstractDataProductService(session).request_input_ports(
            dp.id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=port.id, access_mode_id=second_mode.id
                )
            ],
            "need access",
            actor=actor,
        )

        assert ip.latest_request.access_mode_id == second_mode.id

    def _restricted_time_bound_port(self):
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED,
            data_product_access_duration_type=AccessDurationType.TIME_BOUND,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.DATA_PRODUCT,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
        )
        return port

    def test_renew_input_port__on_active_grant_creates_pending_request(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = self._restricted_time_bound_port()
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=30,
            request__valid_until=date.today() + timedelta(days=10),
        )

        ip = AbstractDataProductService(session).renew_input_port(
            dp.id, port.id, actor=actor
        )

        assert ip.id == link.id
        reqs = _requests_for(link.id, session)
        assert len(reqs) == 2
        assert sum(r.decision == InputPortRequestDecision.PENDING for r in reqs) == 1
        session.refresh(link)
        assert link.status == InputPortStatus.APPROVED

    def test_renew_input_port__consumer_of_private_output_port_of_hidden_data_product(
        self, session
    ):
        actor = UserFactory()
        dp = DataProductFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=dp.id,
            identity_id=actor.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        port = OutputPortFactory(
            data_product=DataProductFactory(visibility=DataProductVisibility.HIDDEN),
            access_function=OutputPortAccessFunction.PRIVATE,
            data_product_access_duration_type=AccessDurationType.TIME_BOUND,
        )
        AccessDurationFactory(
            abstract_data_product_type=AbstractDataProductType.DATA_PRODUCT,
            access_duration_type=AccessDurationType.TIME_BOUND,
            days=30,
        )
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=30,
            request__valid_until=date.today() + timedelta(days=10),
        )
        actor_id, dp_id, port_id, link_id = actor.id, dp.id, port.id, link.id
        session.expunge_all()

        with as_user(session, actor_id):
            ip = AbstractDataProductService(session).renew_input_port(
                dp_id, port_id, actor=session.get(User, actor_id)
            )

        assert ip.id == link_id

    def test_renew_input_port__reuses_previous_justification(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = self._restricted_time_bound_port()
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
            request__justification="original reason",
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=30,
            request__valid_until=date.today() + timedelta(days=10),
        )

        AbstractDataProductService(session).renew_input_port(
            dp.id, port.id, actor=actor
        )

        reqs = _requests_for(link.id, session)
        renewal = next(
            r for r in reqs if r.decision == InputPortRequestDecision.PENDING
        )
        assert renewal.justification == "original reason"

    def test_renew_input_port__blocked_when_a_request_is_already_pending(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = self._restricted_time_bound_port()
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.PENDING,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).renew_input_port(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 400
        assert len(_requests_for(link.id, session)) == 1

    def test_renew_input_port__blocked_when_active_grant_is_permanent(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).renew_input_port(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 400

    def test_renew_input_port__allowed_on_denied_link(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = self._restricted_time_bound_port()
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.DENIED,
        )

        ip = AbstractDataProductService(session).renew_input_port(
            dp.id, port.id, actor=actor
        )

        assert ip.id == link.id
        assert len(_requests_for(link.id, session)) == 2

    def test_renew_input_port__404_when_no_existing_link(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).renew_input_port(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 404

    def test_renew_input_port__access_mode(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(
            access_function=OutputPortAccessFunction.UNRESTRICTED,
        )
        access_mode = AccessModeFactory(name="a mode")
        TechnicalAssetOutputPortAssociationFactory(
            technical_asset=TechnicalAssetFactory(access_modes=[access_mode]),
            output_port=port,
        )
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=30,
            request__valid_until=date.today() + timedelta(days=10),
            request__access_mode_id=access_mode.id,
        )

        ip = AbstractDataProductService(session).renew_input_port(
            dp.id, port.id, actor=actor
        )

        assert ip.id == link.id
        reqs = _requests_for(link.id, session)
        assert len(reqs) == 2
        for req in reqs:
            assert req.access_mode_id == access_mode.id

    def test_revoke_input_port__revokes_the_active_grant(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = self._restricted_time_bound_port()
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=30,
            request__valid_until=date.today() + timedelta(days=10),
        )
        grant = _request_for(link, session)

        ip = AbstractDataProductService(session).revoke_input_port(
            dp.id, port.id, actor=actor
        )

        assert ip.id == link.id
        session.refresh(link)
        session.refresh(grant)
        assert link.status == InputPortStatus.REVOKED
        assert grant.revoked_at is not None
        assert grant.revoked_by_id == actor.id
        assert grant.decision == InputPortRequestDecision.APPROVED

    def test_revoke_input_port__raises_when_no_active_grant(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.PENDING,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).revoke_input_port(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 400

    def test_revoke_input_port__404_when_no_existing_link(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).revoke_input_port(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 404

    def test_cancel_input_port__cancels_the_pending_request(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.PENDING,
        )
        pending = _request_for(link, session)

        ip = AbstractDataProductService(session).cancel_input_port_request(
            dp.id, port.id, actor=actor
        )

        assert ip.id == link.id
        session.refresh(link)
        session.refresh(pending)
        assert link.status == InputPortStatus.CANCELLED
        assert pending.decision == InputPortRequestDecision.CANCELLED
        assert pending.decided_by_id == actor.id
        assert pending.decided_on is not None
        assert pending.revoked_at is None

    def test_cancel_input_port__allows_a_new_request_afterwards(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.PENDING,
        )

        AbstractDataProductService(session).cancel_input_port_request(
            dp.id, port.id, actor=actor
        )

        # A cancelled request frees up the "one pending request per link" slot
        AbstractDataProductService(session).renew_input_port(
            dp.id, port.id, actor=actor
        )

        reqs = _requests_for(link.id, session)
        assert len(reqs) == 2
        assert sum(r.decision == InputPortRequestDecision.PENDING for r in reqs) == 1
        assert sum(r.decision == InputPortRequestDecision.CANCELLED for r in reqs) == 1

    def test_cancel_input_port__raises_when_no_pending_request(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
        )

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).cancel_input_port_request(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 400

    def test_cancel_input_port__404_when_no_existing_link(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)

        with pytest.raises(HTTPException) as exc:
            AbstractDataProductService(session).cancel_input_port_request(
                dp.id, port.id, actor=actor
            )
        assert exc.value.status_code == 404


class TestRevokeOverlappingGrants:
    def test_revoke_input_port__revokes_overlapping_renewed_grants(self, session):
        actor = UserFactory()
        dp = DataProductFactory()
        port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
        link = InputPortFactory(
            consuming_abstract_data_product=dp,
            output_port=port,
            status=DecisionStatus.APPROVED,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=30,
            request__valid_from=date.today() - timedelta(days=5),
            request__valid_until=date.today() + timedelta(days=10),
        )
        InputPortRequestFactory(
            input_port=link,
            decision=InputPortRequestDecision.APPROVED,
            access_duration_type=AccessDurationType.TIME_BOUND,
            requested_duration_days=30,
            valid_from=date.today() - timedelta(days=1),
            valid_until=date.today() + timedelta(days=30),
        )
        session.refresh(link, ["requests"])

        AbstractDataProductService(session).revoke_input_port(
            dp.id, port.id, actor=actor
        )

        session.refresh(link)
        assert link.status == InputPortStatus.REVOKED
        assert len(link.requests) == 2
        assert all(request.revoked_at is not None for request in link.requests)
        assert all(request.revoked_by_id == actor.id for request in link.requests)


class TestRequestInputPortsHiddenDataProduct:
    @pytest.fixture
    def user(self, session):
        return UserFactory(external_id=settings.DEFAULT_USERNAME)

    @staticmethod
    def _port_shared_with(user, **data_product):
        port = OutputPortFactory(
            data_product=DataProductFactory(
                visibility=DataProductVisibility.HIDDEN, **data_product
            ),
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        DatasetRoleAssignmentFactory(
            user_id=user.id,
            output_port_id=port.id,
            role_id=RoleFactory(
                scope=Scope.DATASET, permissions=[Action.HIDDEN__OUTPUT_PORT__READ]
            ).id,
        )
        return port

    @staticmethod
    def _data_product_of(user):
        data_product = DataProductFactory()
        DataProductRoleAssignmentFactory(
            data_product_id=data_product.id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        return data_product

    @staticmethod
    def _request(client, session, kind, consumer, port):
        url = f"/api/v2/{kind}/{consumer.id}/input_ports"
        body = {
            "output_ports": [{"output_port_id": str(port.id)}],
            "justification": "Quarterly forecast",
        }
        session.expunge_all()
        return client.post(url, json=body)

    def test_request_input_ports__output_port_of_hidden_data_product(
        self, client, session, user
    ):
        port = self._port_shared_with(user)
        consumer = self._data_product_of(user)
        consumer_id, port_id = consumer.id, port.id

        response = self._request(client, session, "data_products", consumer, port)

        assert response.status_code == 200, response.text
        input_port = session.scalars(
            select(InputPort).where(InputPort.output_port_id == port_id)
        ).one()
        assert input_port.consuming_abstract_data_product_id == consumer_id
        assert input_port.status == InputPortStatus.PENDING

    def test_request_input_ports__exploration_refused_for_hidden_data_product(
        self, client, session, user
    ):
        port = self._port_shared_with(user)

        response = self._request(
            client, session, "explorations", ExplorationFactory(owner=user), port
        )

        assert response.status_code == 400, response.text

    def test_request_input_ports__deletion_conflict_hides_hidden_data_product_name(
        self, client, session, user
    ):
        port = self._port_shared_with(
            user, name="Secret merger", status=AbstractDataProductStatus.DELETING
        )

        response = self._request(
            client, session, "data_products", self._data_product_of(user), port
        )

        assert response.status_code == 409, response.text
        assert "Secret merger" not in response.text

    def test_renew_input_port__deletion_conflict_hides_hidden_data_product_name(
        self, client, session, user
    ):
        port = self._port_shared_with(
            user, name="Secret merger", status=AbstractDataProductStatus.DELETING
        )
        consumer = self._data_product_of(user)
        InputPortFactory(consuming_abstract_data_product=consumer, output_port=port)
        url = f"/api/v2/data_products/{consumer.id}/input_ports/{port.id}/renew"
        session.expunge_all()

        response = client.post(url)

        assert response.status_code == 409, response.text
        assert "Secret merger" not in response.text

    def test_renew_input_port__deletion_conflict_hidden_from_non_consumers(
        self, client, session, user
    ):
        port = OutputPortFactory(
            name="Secret forecast",
            data_product=DataProductFactory(
                visibility=DataProductVisibility.HIDDEN,
                status=AbstractDataProductStatus.DELETING,
            ),
            access_function=OutputPortAccessFunction.PRIVATE,
        )
        consumer = self._data_product_of(user)
        url = f"/api/v2/data_products/{consumer.id}/input_ports/{port.id}/renew"
        session.expunge_all()

        response = client.post(url)

        assert response.status_code == 404, response.text
        assert "Secret forecast" not in response.text


def _output_port_allowed_consumers(allowed_consumers: str):
    port = OutputPortFactory(access_function=OutputPortAccessFunction.RESTRICTED)
    TechnicalAssetOutputPortAssociationFactory(output_port=port)
    TechnicalAssetTypeAllowedConsumersFactory(allowed_consumers=allowed_consumers)
    return port


class TestConsumingRestrictedOutputPorts:
    @pytest.mark.parametrize("allowed_consumers", ["identities", "none"])
    @pytest.mark.parametrize(
        "consumer_factory", [DataProductFactory, ExplorationFactory]
    )
    def test_request_input_ports__refused_when_not_allowed_for_data_products(
        self, session, allowed_consumers, consumer_factory
    ):
        consumer = consumer_factory()
        port = _output_port_allowed_consumers(allowed_consumers)

        with pytest.raises(HTTPException) as error:
            AbstractDataProductService(session).request_input_ports(
                consumer.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=port.id
                    )
                ],
                "need access",
                actor=UserFactory(),
            )

        assert error.value.status_code == 409

    def test_request_input_ports__allowed_when_allowed_for_data_products(self, session):
        port = _output_port_allowed_consumers("data_products_and_explorations")

        [ip] = AbstractDataProductService(session).request_input_ports(
            DataProductFactory().id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=port.id
                )
            ],
            "need access",
            actor=UserFactory(),
        )

        assert ip.status == InputPortStatus.PENDING

    def test_grant_output_port_access__refused_when_not_allowed_for_data_products(
        self, session
    ):
        port = _output_port_allowed_consumers("identities")

        with pytest.raises(HTTPException) as error:
            AbstractDataProductService(session).grant_output_port_access(
                DataProductFactory().id,
                port.data_product_id,
                port.id,
                "granted",
                None,
                actor=UserFactory(),
            )

        assert error.value.status_code == 409

    def test_renew_input_port__refused_when_not_allowed_for_data_products(
        self, session
    ):
        consumer = DataProductFactory()
        port = _output_port_allowed_consumers("identities")
        InputPortFactory(
            consuming_abstract_data_product=consumer,
            output_port=port,
            status=InputPortStatus.EXPIRED,
            request__valid_until=date.today() - timedelta(days=1),
        )

        with pytest.raises(HTTPException) as error:
            AbstractDataProductService(session).renew_input_port(
                consumer.id, port.id, actor=UserFactory()
            )

        assert error.value.status_code == 409

    def test_renew_output_port_as_input_port__refused_when_not_allowed_for_data_products(
        self, session
    ):
        consumer = DataProductFactory()
        port = _output_port_allowed_consumers("identities")
        InputPortFactory(
            consuming_abstract_data_product=consumer,
            output_port=port,
            status=InputPortStatus.EXPIRED,
            request__valid_until=date.today() - timedelta(days=1),
        )

        with pytest.raises(HTTPException) as error:
            AbstractDataProductService(session).renew_output_port_as_input_port(
                data_product_id=port.data_product_id,
                output_port_id=port.id,
                consuming_data_product_id=consumer.id,
                actor=UserFactory(),
            )

        assert error.value.status_code == 409


class TestOutputPortLinkedToRequester:
    def _requester_and_wanted_port(self, visibility=DataProductVisibility.DISCOVERABLE):
        requester = DataProductFactory(visibility=visibility)
        wanted = OutputPortFactory()
        other_consumer = DataProductFactory()
        for port in (wanted, OutputPortFactory(data_product=requester)):
            InputPortFactory(
                consuming_abstract_data_product=other_consumer, output_port=port
            )
        return requester, wanted

    def test_request_input_ports(self, session):
        requester, wanted = self._requester_and_wanted_port()

        [ip] = AbstractDataProductService(session).request_input_ports(
            requester.id,
            [
                RequestInputPortsForAbstractDataProductRequestItem(
                    output_port_id=wanted.id
                )
            ],
            "need access",
            actor=UserFactory(),
        )

        assert ip.output_port_id == wanted.id

    @pytest.mark.parametrize("visibility", DataProductVisibility)
    def test_grant_output_port_access(self, visibility, session):
        requester, wanted = self._requester_and_wanted_port(visibility)
        owner_id, requester_id = UserFactory().id, requester.id
        producer_id, wanted_id = wanted.data_product_id, wanted.id
        session.expunge_all()

        with as_user(session, owner_id):
            ip = AbstractDataProductService(session).grant_output_port_access(
                requester_id,
                producer_id,
                wanted_id,
                "granted",
                None,
                actor=session.get(User, owner_id),
            )

        assert ip.consuming_abstract_data_product_id == requester_id
        assert ip.status == InputPortStatus.APPROVED

    def test_request_input_ports__own_output_port(self, session):
        requester = DataProductFactory()
        own_port = OutputPortFactory(data_product=requester)

        with pytest.raises(HTTPException) as error:
            AbstractDataProductService(session).request_input_ports(
                requester.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=own_port.id
                    )
                ],
                "need access",
                actor=UserFactory(),
            )

        assert error.value.status_code == 400
