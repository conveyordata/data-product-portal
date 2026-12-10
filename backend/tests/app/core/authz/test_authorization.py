from datetime import UTC, datetime, timedelta

import pytest

from app.core.authz.actions import AuthorizationAction
from app.core.authz.authorization import Authorization
from app.data_products.output_ports.enums import OutputPortAccessFunction
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)


class TestHasAccess:
    @staticmethod
    def _has_access(session, member, port, act: AuthorizationAction) -> bool:
        return Authorization(session).has_access(
            sub=str(member.id),
            dom=str(port.data_product.domain_id),
            obj=str(port.id),
            parent=str(port.data_product_id),
            act=act,
        )

    def test_has_access__consumer_member_through_a_group_reads_invite_only_output_port(
        self, session
    ):
        member = UserFactory()
        group = GroupFactory()
        GroupMembershipFactory(group=group, member=member)
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=group.id,
            data_product_id=consumer.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        port = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        InputPortFactory(consuming_abstract_data_product=consumer, output_port=port)

        assert self._has_access(
            session, member, port, AuthorizationAction.HIDDEN__OUTPUT_PORT__READ
        )

    def test_has_access__consuming_grants_no_other_action(self, session):
        member = UserFactory()
        consumer = DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=member.id,
            data_product_id=consumer.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        port = OutputPortFactory(access_function=OutputPortAccessFunction.PRIVATE)
        InputPortFactory(consuming_abstract_data_product=consumer, output_port=port)

        assert not self._has_access(
            session, member, port, AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES
        )

    def test_has_access__allows_elevated_admin(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)
        port = OutputPortFactory()

        assert self._has_access(
            session, user, port, AuthorizationAction.OUTPUT_PORT__DELETE
        )

    def test_has_access__admin_alone_does_not_grant_become_admin(self, session):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id)

        assert not Authorization(session).has_access(
            sub=str(user.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__BECOME_ADMIN,
        )

    @pytest.mark.parametrize(
        "elevation",
        [
            {"expiry": datetime.now(UTC) - timedelta(seconds=1)},
            {"revoked_at": datetime.now(UTC)},
        ],
        ids=["expired", "revoked"],
    )
    def test_has_access__denies_ended_elevation(self, session, elevation):
        user = UserFactory()
        AdminElevationFactory(user_id=user.id, **elevation)
        port = OutputPortFactory()

        assert not self._has_access(
            session, user, port, AuthorizationAction.OUTPUT_PORT__DELETE
        )
