import asyncio

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.mcp.deps import mcp_acting_as
from app.mcp.mcp import mcp
from tests.factories import (
    AccessModeFactory,
    DatasetRoleAssignmentFactory,
    ExplorationFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
    UserFactory,
)


def call_as(user, tool: str, **arguments) -> dict:
    with mcp_acting_as(user.id):
        result = asyncio.run(mcp.call_tool(tool, arguments, run_middleware=False))
    assert result.structured_content is not None
    return result.structured_content


def test_propose_access_request__proposes_without_requesting(session):
    output_port = OutputPortFactory(name="Sales performance")

    result = call_as(
        UserFactory(), "propose_access_request", output_port_id=str(output_port.id)
    )

    assert result["action"] == {
        "kind": "request_access",
        "output_port_id": str(output_port.id),
        "data_product_id": str(output_port.data_product_id),
        "title": "Sales performance",
        "access_modes": [],
        "linked_consumer_ids": [],
    }


def test_propose_access_request__lists_access_modes_and_own_consumers_with_access(
    session,
):
    user = UserFactory()
    mode = AccessModeFactory(name="Read")
    output_port = OutputPortFactory()
    TechnicalAssetOutputPortAssociationFactory(
        output_port=output_port,
        technical_asset=TechnicalAssetFactory(
            owner=output_port.data_product, access_modes=[mode]
        ),
    )
    mine = ExplorationFactory(owner=user)
    InputPortFactory(
        output_port=output_port,
        consuming_abstract_data_product=mine,
        status=InputPortStatus.PENDING,
    )
    InputPortFactory(output_port=output_port, status=InputPortStatus.APPROVED)

    action = call_as(
        user, "propose_access_request", output_port_id=str(output_port.id)
    )["action"]

    assert action["access_modes"] == [{"id": str(mode.id), "name": "Read"}]
    assert action["linked_consumer_ids"] == [str(mine.id)]


def test_propose_review__proposes_a_request_waiting_for_the_user(session):
    user = UserFactory()
    input_port = InputPortFactory(status=DecisionStatus.PENDING)
    role = RoleFactory(
        scope=Scope.DATASET,
        permissions=[Action.OUTPUT_PORT__APPROVE_DATAPRODUCT_ACCESS_REQUEST],
    )
    DatasetRoleAssignmentFactory(
        user_id=user.id, role_id=role.id, output_port_id=input_port.output_port.id
    )
    [pending] = call_as(user, "get_current_user")["pending_actions"]

    result = call_as(user, "propose_review", request_id=pending["id"])

    assert result["action"] == {
        "kind": "review_request",
        "request_id": pending["id"],
        "title": f"{input_port.consuming_abstract_data_product.name} requests access to "
        f"{input_port.output_port.name}",
    }


def test_propose_review__refuses_a_request_not_waiting_for_the_user(session):
    input_port = InputPortFactory(status=DecisionStatus.PENDING)

    result = call_as(UserFactory(), "propose_review", request_id=str(input_port.id))

    assert "error" in result
