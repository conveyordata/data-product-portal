import asyncio
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest

from app.authorization.roles.schema import Scope
from app.core.authz.actions import AuthorizationAction
from app.core.authz.authorization import Authorization
from app.core.authz.resolvers import EmptyResolver
from app.data_products.output_ports.enums import OutputPortAccessFunction
from tests.factories import (
    AdminElevationFactory,
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DomainFactory,
    DomainRoleAssignmentFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortFactory,
    MachineUserFactory,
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

    def test_has_access__global_action_grants_domain_action_in_every_domain(
        self, session, everyone_role_permissions
    ):
        user = UserFactory()
        GlobalRoleAssignmentFactory(
            identity_id=user.id,
            role_id=RoleFactory(
                scope=Scope.GLOBAL,
                permissions=[AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT],
            ).id,
        )

        with everyone_role_permissions(permissions=[]):
            assert _may_create_in(session, user, str(DomainFactory().id))
            assert _may_create_in(session, user, "*")

    def test_has_access__domain_action_only_in_its_domain(
        self, session, everyone_role_permissions
    ):
        user, domain = UserFactory(), DomainFactory()
        DomainRoleAssignmentFactory(
            identity_id=user.id,
            domain_id=domain.id,
            permissions=[AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT],
        )

        with everyone_role_permissions(permissions=[]):
            assert _may_create_in(session, user, str(domain.id))
            assert not _may_create_in(session, user, str(DomainFactory().id))
            assert not _may_create_in(session, user, "*")

    def test_has_access__data_product_role_grants_no_domain_action(
        self, session, everyone_role_permissions
    ):
        user, data_product = UserFactory(), DataProductFactory()
        DataProductRoleAssignmentFactory(
            identity_id=user.id,
            data_product_id=data_product.id,
            role_id=RoleFactory(
                scope=Scope.DATA_PRODUCT,
                permissions=[AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT],
            ).id,
        )

        with everyone_role_permissions(permissions=[]):
            assert not _may_create_in(session, user, str(data_product.domain_id))


class TestHasAccessScopedMachineUser:
    @staticmethod
    def _machine_user_with_owner_role(data_product, **kwargs):
        machine_user = MachineUserFactory(**kwargs)
        DataProductRoleAssignmentFactory(
            identity_id=machine_user.id,
            data_product_id=data_product.id,
            role_id=RoleFactory.data_product_owner().id,
        )
        return machine_user

    @staticmethod
    def _can_update(session, machine_user, *, obj, parent="*"):
        return Authorization(session).has_access(
            sub=str(machine_user.id),
            dom="*",
            obj=str(obj),
            parent=str(parent),
            act=AuthorizationAction.DATA_PRODUCT__UPDATE_PROPERTIES,
        )

    def test_has_access__scoped_machine_user_acts_on_its_data_product(self, session):
        data_product = DataProductFactory()
        machine_user = self._machine_user_with_owner_role(
            data_product, data_product_id=data_product.id
        )

        assert self._can_update(session, machine_user, obj=data_product.id)

    def test_has_access__scoped_machine_user_acts_on_output_ports_of_its_data_product(
        self, session
    ):
        data_product = DataProductFactory()
        machine_user = self._machine_user_with_owner_role(
            data_product, data_product_id=data_product.id
        )
        port = OutputPortFactory(data_product=data_product)

        assert Authorization(session).has_access(
            sub=str(machine_user.id),
            dom="*",
            obj=str(port.id),
            parent=str(data_product.id),
            act=AuthorizationAction.OUTPUT_PORT__UPDATE_PROPERTIES,
        )

    def test_has_access__scoped_machine_user_is_denied_on_another_data_product(
        self, session
    ):
        scope, other = DataProductFactory(), DataProductFactory()
        machine_user = self._machine_user_with_owner_role(
            other, data_product_id=scope.id
        )

        assert not self._can_update(session, machine_user, obj=other.id)

    def test_has_access__scoped_machine_user_is_denied_on_everything_global(
        self, session
    ):
        data_product = DataProductFactory()
        machine_user = self._machine_user_with_owner_role(
            data_product, data_product_id=data_product.id
        )

        assert not Authorization(session).has_access(
            sub=str(machine_user.id),
            dom="*",
            obj="*",
            act=AuthorizationAction.GLOBAL__REQUEST_DATAPRODUCT_ACCESS,
        )

    def test_has_access__unscoped_machine_user_is_not_limited(self, session):
        data_product = DataProductFactory()
        machine_user = self._machine_user_with_owner_role(data_product)

        assert self._can_update(session, machine_user, obj=data_product.id)


class TestCombinations:
    GRANTED = AuthorizationAction.GLOBAL__REQUEST_DATAPRODUCT_ACCESS
    REFUSED = AuthorizationAction.GLOBAL__REQUEST_OUTPUT_PORT_ACCESS

    @pytest.mark.parametrize(
        ("actions", "all_of", "any_of"),
        [
            ((GRANTED, GRANTED), True, True),
            ((GRANTED, REFUSED), False, True),
            ((REFUSED, GRANTED), False, True),
            ((REFUSED, REFUSED), False, False),
        ],
    )
    def test_allows__combines_its_rules(
        self, session, everyone_role_permissions, actions, all_of, any_of
    ):
        user = UserFactory()
        rules = [Authorization.enforce(action, EmptyResolver) for action in actions]

        with everyone_role_permissions(permissions=[self.GRANTED]):
            assert _allows(session, user, Authorization.all_of(*rules)) is all_of
            assert _allows(session, user, Authorization.any_of(*rules)) is any_of

    @pytest.mark.parametrize("combine", [Authorization.all_of, Authorization.any_of])
    def test_all_of_and_any_of__need_two_rules(self, combine):
        with pytest.raises(ValueError, match="needs at least two rules"):
            combine(Authorization.enforce(self.GRANTED, EmptyResolver))

    def test_checks__lists_nested_checks_in_order(self):
        a, b, c = (
            Authorization.enforce(action, EmptyResolver)
            for action in (self.GRANTED, self.REFUSED, self.GRANTED)
        )

        rule = Authorization.all_of(a, Authorization.any_of(b, c))

        assert rule.checks() == (a, b, c)


def _may_create_in(session, user, domain: str) -> bool:
    return Authorization(session).has_access(
        sub=str(user.id),
        dom=domain,
        obj=domain,
        act=AuthorizationAction.DOMAIN__CREATE_DATA_PRODUCT,
    )


def _allows(session, user, rule) -> bool:
    return asyncio.run(rule.allows(None, str(user.id), session))


@pytest.mark.parametrize(
    ("method", "path", "body", "loc"),
    [
        ("delete", "/api/v2/data_products/not-a-uuid", None, ["path", "id"]),
        ("delete", "/api/v2/data_products/*", None, ["path", "id"]),
        (
            "get",
            "/api/v2/data_products/0f8fad5b-d9cb-469f-a165-70867728950e/output_ports/not-a-uuid",
            None,
            ["path", "id"],
        ),
        (
            "delete",
            "/api/v2/authz/role_assignments/data_product/not-a-uuid",
            None,
            ["path", "id"],
        ),
        (
            "post",
            "/api/v2/authz/role_assignments/domain",
            {
                "domain_id": "not-a-uuid",
                "identity_id": str(uuid4()),
                "role_id": str(uuid4()),
            },
            ["body", "domain_id"],
        ),
        (
            "post",
            "/api/v2/authz/role_assignments/domain",
            {"domain_id": 1, "identity_id": str(uuid4()), "role_id": str(uuid4())},
            ["body", "domain_id"],
        ),
    ],
)
def test_enforce__rejects_a_malformed_object_id(client, method, path, body, loc):
    response = client.request(method, path, json=body)

    assert response.status_code == 422
    assert response.json()["detail"][0]["loc"] == loc
