import asyncio

import pytest
from fastmcp.exceptions import ToolError

from app.abstract_data_product.input_ports.enums import InputPortRequestDecision
from app.core.authz import Action
from app.data_products.model import DataProductVisibility
from app.mcp.deps import mcp_acting_as
from app.mcp.mcp import mcp
from app.settings import settings
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    GlobalRoleAssignmentFactory,
    GroupFactory,
    GroupMembershipFactory,
    InputPortRequestFactory,
    OutputPortFactory,
    RoleFactory,
    UserFactory,
)


def call_as(user, tool: str, **arguments) -> dict:
    with mcp_acting_as(user.id):
        result = asyncio.run(mcp.call_tool(tool, arguments, run_middleware=False))
    assert result.structured_content is not None
    return result.structured_content


def test_get_current_user__roles_held_directly_and_through_a_group(session):
    user = UserFactory()
    group = GroupFactory()
    GroupMembershipFactory(group=group, member=user)
    direct, through_group = DataProductFactory(), DataProductFactory()
    for identity, data_product, name in (
        (user, direct, "Direct role"),
        (group, through_group, "Group role"),
    ):
        DataProductRoleAssignmentFactory(
            identity_id=identity.id,
            data_product_id=data_product.id,
            role_id=RoleFactory(scope="data_product", name=name).id,
        )

    me = call_as(user, "get_current_user")

    assert me["groups"] == [{"id": str(group.id), "display_name": group.display_name}]
    assert {dp["id"]: dp["roles"] for dp in me["data_products"]} == {
        str(direct.id): ["Direct role"],
        str(through_group.id): ["Group role"],
    }


def test_get_enabled_integrations__lists_the_enabled_plugins(session):
    integrations = call_as(UserFactory(), "get_enabled_integrations")["integrations"]

    assert {integration["plugin"] for integration in integrations} == set(
        settings.ENABLED_PLUGINS
    )


def test_get_current_user__what_to_create(session, everyone_role_permissions):
    user = UserFactory()
    role = RoleFactory(scope="global", permissions=[Action.GLOBAL__CREATE_DATAPRODUCT])
    GlobalRoleAssignmentFactory(identity_id=user.id, role_id=role.id)

    with everyone_role_permissions(permissions=[]):
        me = call_as(user, "get_current_user")

    assert me["can_create_data_products"] is True
    assert me["can_create_explorations"] is False


def test_get_current_user__counts_requests(session):
    me = call_as(UserFactory(), "get_current_user")

    assert (me["pending_actions_count"], me["my_requests_count"]) == (0, 0)


def test_get_current_user__requests_in_short(session):
    user = UserFactory()
    consumer = DataProductFactory(name="Churn model")
    port = OutputPortFactory(name="Sales performance")
    owner = UserFactory(first_name="Ann", last_name="Owner")
    pending, denied = (
        InputPortRequestFactory(
            requested_by=user,
            decision=decision,
            decision_note=note,
            decided_by=decider,
            input_port__consuming_abstract_data_product=consumer,
            input_port__output_port=port,
        )
        for decision, note, decider in (
            (InputPortRequestDecision.PENDING, None, None),
            (InputPortRequestDecision.DENIED, "Holds personal data", owner),
        )
    )
    short = {
        "type": "InputPort",
        "output_port": "Sales performance",
        "for": "Churn model",
        "link": f"/marketplace/{port.data_product_id}/datasets/{port.id}",
    }

    me = call_as(user, "get_current_user")

    assert sorted(me["my_requests"], key=lambda r: r["decision"]) == [
        short
        | {
            "decision": "denied",
            "decision_note": "Holds personal data",
            "decided_by": "Ann Owner",
        },
        short | {"decision": "pending", "id": str(pending.id)},
    ]


def test_get_allowed_actions__follows_the_role_on_that_data_product(session):
    user = UserFactory()
    mine, other = DataProductFactory(), DataProductFactory()
    role = RoleFactory(scope="data_product", permissions=[Action.DATA_PRODUCT__DELETE])
    DataProductRoleAssignmentFactory(
        identity_id=user.id, data_product_id=mine.id, role_id=role.id
    )

    def allowed_on(data_product) -> dict:
        return call_as(
            user,
            "get_allowed_actions",
            resource_type="data_product",
            resource_id=str(data_product.id),
        )

    assert allowed_on(mine)["allowed"] == ["DELETE"]
    assert "CREATE_USER" in allowed_on(mine)["not_allowed"]
    assert allowed_on(other)["allowed"] == []


def test_get_allowed_actions__hides_data_products_the_user_cannot_see(session):
    hidden = DataProductFactory(visibility=DataProductVisibility.HIDDEN)

    with pytest.raises(ToolError, match="does not exist"):
        call_as(
            UserFactory(),
            "get_allowed_actions",
            resource_type="data_product",
            resource_id=str(hidden.id),
        )


def test_get_allowed_actions__needs_a_resource_outside_the_portal_scope(session):
    with pytest.raises(ToolError, match="resource_id is required"):
        call_as(UserFactory(), "get_allowed_actions", resource_type="data_product")
    portal = call_as(UserFactory(), "get_allowed_actions", resource_type="portal")
    assert "CREATE_GROUP" in portal["not_allowed"]
    assert "CREATE_OUTPUT_PORT" not in portal["allowed"] + portal["not_allowed"]
