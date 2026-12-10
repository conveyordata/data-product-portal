from datetime import datetime, timezone

import pytest
from fastapi import HTTPException

from app.authorization.role_assignments.output_port.schema import (
    UpdateOutputPortRoleAssignment,
)
from app.authorization.role_assignments.output_port.service import RoleAssignmentService
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from tests.factories import (
    DatasetRoleAssignmentFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)


class TestDatasetRoleAssignmentsService:
    def test_user_has_permission(self, session):
        service = RoleAssignmentService(db=session)
        dataset = OutputPortFactory()
        action = Action.OUTPUT_PORT__READ_INTEGRATIONS

        authorized_users = service.users_with_authz_action(
            dataset_id=dataset.id,
            action=action,
        )
        assert len(authorized_users) == 0

        user = UserFactory()
        role = RoleFactory(scope=Scope.DATASET, permissions=[action])
        DatasetRoleAssignmentFactory(
            output_port_id=dataset.id, user_id=user.id, role_id=role.id
        )

        authorized_users = service.users_with_authz_action(
            dataset_id=dataset.id,
            action=action,
        )
        assert user.id in (auth_user.id for auth_user in authorized_users)

    def test_users_with_authz_action__skips_deactivated_users(self, session):
        output_port = OutputPortFactory()
        action = Action.OUTPUT_PORT__READ_INTEGRATIONS
        role = RoleFactory(scope=Scope.DATASET, permissions=[action])
        active_user = UserFactory()
        deactivated_user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        for user in (active_user, deactivated_user):
            DatasetRoleAssignmentFactory(
                output_port_id=output_port.id, user_id=user.id, role_id=role.id
            )

        authorized_users = RoleAssignmentService(db=session).users_with_authz_action(
            dataset_id=output_port.id,
            action=action,
        )

        assert {user.id for user in authorized_users} == {active_user.id}

    def test_update_assignment__role_change_for_deactivated_user_is_refused(
        self, session
    ):
        user = UserFactory(deactivated_at=datetime.now(tz=timezone.utc))
        assignment = DatasetRoleAssignmentFactory(
            output_port_id=OutputPortFactory().id,
            user_id=user.id,
            role_id=RoleFactory(scope=Scope.DATASET).id,
        )
        request = UpdateOutputPortRoleAssignment(
            id=assignment.id, role_id=RoleFactory(scope=Scope.DATASET).id
        )

        with pytest.raises(HTTPException) as exc_info:
            RoleAssignmentService(db=session).update_assignment(
                request, actor=UserFactory()
            )

        assert exc_info.value.status_code == 400
