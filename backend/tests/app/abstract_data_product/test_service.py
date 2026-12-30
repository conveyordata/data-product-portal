from unittest.mock import MagicMock, patch

import pytest

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.schema_request import (
    RequestInputPortsForAbstractDataProductRequestItem,
)
from app.abstract_data_product.service import AbstractDataProductService
from app.authorization.role_assignments.enums import DecisionStatus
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
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)
from tests.session_util import as_user


class TestAbstractDataProductService:
    @patch("app.abstract_data_product.service.email.send_dataset_link_email")
    def test_input_port_request_email_not_sent_when_requester_is_only_approver(
        self,
        mock_send_email,
        session,
    ):
        actor = UserFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        input_port = InputPortFactory(
            consuming_abstract_data_product=DataProductFactory(),
            output_port=output_port,
            request__requested_by=actor,
            status=DecisionStatus.PENDING,
        )
        approver_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
        )
        DatasetRoleAssignmentFactory(
            output_port=output_port,
            role_id=approver_role.id,
            user_id=actor.id,
        )
        background_tasks = MagicMock()

        with as_user(session, UserFactory().id):
            session.refresh(input_port, ["requests"])
            AbstractDataProductService(
                session
            ).send_input_port_requested_emails_to_output_port_owners(
                [input_port],
                background_tasks,
                actor,
            )

        mock_send_email.assert_not_called()
        background_tasks.add_task.assert_not_called()

    @patch("app.abstract_data_product.service.email.send_dataset_link_email")
    def test_input_port_request_email_excludes_requester_from_approvers(
        self,
        mock_send_email,
        session,
    ):
        actor = UserFactory()
        other_approver = UserFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        input_port = InputPortFactory(
            consuming_abstract_data_product=DataProductFactory(),
            output_port=output_port,
            request__requested_by=actor,
            status=DecisionStatus.PENDING,
        )
        approver_role = RoleFactory(
            scope=Scope.DATASET,
            permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
        )
        for user in [actor, other_approver]:
            DatasetRoleAssignmentFactory(
                output_port=output_port,
                role_id=approver_role.id,
                user_id=user.id,
            )
        background_tasks = MagicMock()

        with as_user(session, UserFactory().id):
            session.refresh(input_port, ["requests"])
            AbstractDataProductService(
                session
            ).send_input_port_requested_emails_to_output_port_owners(
                [input_port],
                background_tasks,
                actor,
            )

        mock_send_email.assert_called_once()
        approvers = mock_send_email.call_args.kwargs["approvers"]
        assert {approver.id for approver in approvers} == {other_approver.id}
        assert actor.id not in {approver.id for approver in approvers}
        background_tasks.add_task.assert_called_once_with(mock_send_email.return_value)

    def test_get_input_ports__filters_private_for_not_owner(self, session):
        """A non-owner should not be able to see the input port, if we want to change functionality, we should at least redact it"""
        op = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        ip = InputPortFactory(output_port=op)

        with as_user(session, UserFactory().id):
            input_ports = AbstractDataProductService(session).get_input_ports(
                ip.consuming_abstract_data_product_id,
            )
        assert len(input_ports) == 0

    def test_get_input_ports__shows_private_for_owner(self, session):
        op = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        ip = InputPortFactory(output_port=op)
        user = UserFactory(external_id=settings.DEFAULT_USERNAME)

        DataProductRoleAssignmentFactory(
            data_product_id=ip.consuming_abstract_data_product_id,
            identity_id=user.id,
            role_id=RoleFactory.data_product_owner().id,
        )

        with as_user(session, user.id):
            input_ports = AbstractDataProductService(session).get_input_ports(
                ip.consuming_abstract_data_product_id,
            )
        assert ip.id in [ip.id for ip in input_ports]

    @staticmethod
    def give_approver_role(user, output_port, scope=Scope.DATASET):
        role = RoleFactory(
            scope=scope,
            permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
        )
        if scope == Scope.DATASET:
            DatasetRoleAssignmentFactory(
                user_id=user.id, output_port_id=output_port.id, role_id=role.id
            )
        else:
            DataProductRoleAssignmentFactory(
                identity_id=user.id,
                data_product_id=output_port.data_product_id,
                role_id=role.id,
            )

    @staticmethod
    def request_input_port(session, output_port, actor):
        consumer = DataProductFactory()
        with as_user(session, actor.id):
            [input_port] = AbstractDataProductService(session).request_input_ports(
                consumer.id,
                [
                    RequestInputPortsForAbstractDataProductRequestItem(
                        output_port_id=output_port.id
                    )
                ],
                "Quarterly forecast",
                actor=actor,
            )
        return input_port

    @pytest.mark.parametrize("scope", [Scope.DATASET, Scope.DATA_PRODUCT])
    @patch("app.abstract_data_product.service.email.send_dataset_link_email")
    def test_request_input_ports__approved_when_requester_may_approve(
        self, mock_send_email, session, scope
    ):
        actor = UserFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        self.give_approver_role(actor, output_port, scope)
        self.give_approver_role(UserFactory(), output_port)

        input_port = self.request_input_port(session, output_port, actor)
        AbstractDataProductService(
            session
        ).send_input_port_requested_emails_to_output_port_owners(
            [input_port], MagicMock(), actor
        )

        assert input_port.status == InputPortStatus.APPROVED
        assert input_port.active_grant.decided_by_id == actor.id
        assert (
            input_port.active_grant.decision_note
            == "Auto approved because the requester can approve requests for this Output Port"
        )
        mock_send_email.assert_not_called()

    def test_request_input_ports__waits_when_requester_may_not_approve(self, session):
        actor = UserFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        self.give_approver_role(actor, OutputPortFactory())

        input_port = self.request_input_port(session, output_port, actor)

        assert input_port.status == InputPortStatus.PENDING
        assert input_port.pending_request is not None

    def test_request_input_ports__waits_when_requester_is_only_admin(self, session):
        actor = UserFactory()
        AdminElevationFactory(user_id=actor.id)
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )

        input_port = self.request_input_port(session, output_port, actor)

        assert input_port.status == InputPortStatus.PENDING

    def test_renew_input_port__approved_when_requester_may_approve(self, session):
        actor = UserFactory()
        output_port = OutputPortFactory(
            access_function=OutputPortAccessFunction.RESTRICTED
        )
        self.give_approver_role(actor, output_port)
        consumer = DataProductFactory()
        InputPortFactory(
            output_port=output_port,
            consuming_abstract_data_product=consumer,
            request__requested_by=actor,
            request__access_duration_type=AccessDurationType.TIME_BOUND,
            request__requested_duration_days=5,
            request__valid_from=utc_today(),
            request__valid_until=utc_today(),
            status=InputPortStatus.APPROVED,
        )

        with as_user(session, actor.id):
            input_port = AbstractDataProductService(session).renew_input_port(
                consumer.id, output_port.id, actor=actor
            )

        assert input_port.pending_request is None
        assert input_port.active_grant.valid_until is None
