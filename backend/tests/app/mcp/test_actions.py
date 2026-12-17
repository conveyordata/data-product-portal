import asyncio

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.mcp.deps import mcp_acting_as
from app.mcp.mcp import mcp
from tests.factories import (
    DatasetRoleAssignmentFactory,
    ExplorationFactory,
    InputPortFactory,
    OutputPortFactory,
    RoleFactory,
    TechnicalAssetFactory,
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
        "title": "Request access to Sales performance",
        "path": "/marketplace/cart",
        "output_port_id": str(output_port.id),
        "data_product_id": str(output_port.data_product_id),
    }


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
        "title": f"{input_port.consuming_abstract_data_product.name} requests access to "
        f"{input_port.output_port.name}",
        "path": "/studio?tab=pending-requests",
        "request_id": pending["id"],
    }


def test_propose_review__refuses_a_request_not_waiting_for_the_user(session):
    input_port = InputPortFactory(status=DecisionStatus.PENDING)

    result = call_as(UserFactory(), "propose_review", request_id=str(input_port.id))

    assert "error" in result


def test_propose_form__prefills_only_what_the_user_gave(session):
    action = call_as(
        UserFactory(), "propose_form", form="create_data_product", name="Churn"
    )["action"]

    assert action["kind"] == "create_data_product"
    assert action["path"] == "/studio/new"
    assert action["prefill"] == {"name": "Churn"}


def test_propose_form__opens_the_page_of_the_item(session):
    output_port = OutputPortFactory(name="Sales performance")
    asset = TechnicalAssetFactory(owner=output_port.data_product, name="Orders")
    member = UserFactory(first_name="Jane", last_name="Doe")
    product = output_port.data_product_id

    def propose(**arguments):
        return call_as(UserFactory(), "propose_form", **arguments)["action"]

    team = propose(
        form="add_team_member",
        output_port_id=str(output_port.id),
        user_id=str(member.id),
    )
    link = propose(
        form="link_technical_asset",
        output_port_id=str(output_port.id),
        technical_asset_id=str(asset.id),
    )
    note = propose(
        form="post_announcement",
        output_port_id=str(output_port.id),
        message="Down today",
    )

    assert team["path"] == f"/studio/{product}/output-port/{output_port.id}?tab=team"
    assert team["prefill"] == {"user_id": str(member.id)}
    assert team["title"] == "Add Jane Doe to the team of Sales performance"
    assert link["path"] == f"/studio/{product}?tab=outputs"
    assert link["prefill"] == {
        "output_port_id": str(output_port.id),
        "technical_asset_id": str(asset.id),
    }
    assert note["path"] == (
        f"/studio/{product}/output-port/{output_port.id}?tab=announcements"
    )
    assert note["prefill"] == {"message": "Down today"}


def test_propose_form__needs_the_item_the_form_belongs_to(session):
    result = call_as(UserFactory(), "propose_form", form="create_output_port", name="X")

    assert "error" in result


def test_propose_form__opens_the_users_own_exploration(session):
    user = UserFactory()
    exploration = ExplorationFactory(owner=user, name="Forecast")

    action = call_as(
        user,
        "propose_form",
        form="edit_exploration",
        exploration_id=str(exploration.id),
        description="Churn per region",
    )["action"]

    assert action["title"] == "Edit Forecast"
    assert action["path"] == f"/studio/exploration/{exploration.id}/edit"
    assert action["prefill"] == {"description": "Churn per region"}


def test_propose_form__refuses_to_link_an_asset_of_another_data_product(session):
    output_port = OutputPortFactory()

    result = call_as(
        UserFactory(),
        "propose_form",
        form="link_technical_asset",
        output_port_id=str(output_port.id),
        technical_asset_id=str(TechnicalAssetFactory().id),
    )

    assert "error" in result
