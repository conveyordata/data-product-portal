import asyncio

from app.authorization.role_assignments.enums import DecisionStatus
from app.authorization.roles.schema import Scope
from app.core.authz import Action
from app.mcp.deps import mcp_acting_as
from app.mcp.mcp import mcp
from tests.factories import (
    DataProductFactory,
    DataProductRoleAssignmentFactory,
    DataProductTypeFactory,
    DatasetRoleAssignmentFactory,
    DomainFactory,
    ExplorationFactory,
    InputPortFactory,
    LifecycleFactory,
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


def test_propose_form__fills_the_choices_the_user_named(session):
    user = UserFactory(first_name="Ann", last_name="Owner")
    colleague = UserFactory(email="bo@example.com")
    domain = DomainFactory(name="Customer Insights")
    kind = DataProductTypeFactory(name="Reporting")
    lifecycle = LifecycleFactory(name="Draft")

    action = call_as(
        user,
        "propose_form",
        form="create_data_product",
        name="Test MCP App",
        domain="customer insights",
        data_product_type="Reporting",
        status="Draft",
        owners=["me", "bo@example.com"],
    )["action"]

    assert action["prefill"] == {
        "name": "Test MCP App",
        "domain_id": str(domain.id),
        "type_id": str(kind.id),
        "lifecycle_id": str(lifecycle.id),
        "owners": [str(user.id), str(colleague.id)],
    }


def test_propose_form__fills_owners_only_on_a_new_data_product(session):
    product = DataProductFactory()

    result = call_as(
        UserFactory(),
        "propose_form",
        form="edit_data_product",
        data_product_id=str(product.id),
        owners=["me"],
    )

    assert "add_team_member" in result["error"]
    assert "action" not in result


def test_propose_form__lists_the_choices_for_an_unknown_name(session):
    DomainFactory(name="Customer Insights")

    result = call_as(
        UserFactory(), "propose_form", form="create_data_product", domain="Sales"
    )

    assert "Customer Insights" in result["error"]
    assert "action" not in result


def test_propose_form__opens_the_page_of_the_item(session):
    output_port = OutputPortFactory(name="Sales performance")
    asset = TechnicalAssetFactory(owner=output_port.data_product, name="Orders")
    member = UserFactory(first_name="Jane", last_name="Doe")
    product = output_port.data_product_id
    owner = UserFactory()
    DataProductRoleAssignmentFactory(
        identity_id=owner.id,
        data_product_id=product,
        role_id=RoleFactory(
            scope=Scope.DATA_PRODUCT, permissions=[Action.DATA_PRODUCT__CREATE_USER]
        ).id,
    )

    def propose(**arguments):
        return call_as(owner, "propose_form", **arguments)["action"]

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


def test_propose_form__sends_someone_who_cannot_add_members_to_join_team(session):
    product = DataProductFactory()

    result = call_as(
        UserFactory(),
        "propose_form",
        form="add_team_member",
        data_product_id=str(product.id),
        user_id=str(UserFactory().id),
    )

    assert "join_team" in result["error"]


def test_propose_form__asks_to_join_a_team_once(session):
    user = UserFactory()
    product = DataProductFactory(name="Churn")

    def join() -> dict:
        return call_as(
            user, "propose_form", form="join_team", data_product_id=str(product.id)
        )

    first = join()["action"]
    DataProductRoleAssignmentFactory(
        identity_id=user.id,
        data_product_id=product.id,
        role_id=RoleFactory(scope=Scope.DATA_PRODUCT).id,
        decision=DecisionStatus.PENDING,
    )

    assert (first["title"], first["path"]) == (
        "Ask to join the team of Churn",
        f"/studio/{product.id}",
    )
    assert "already asked" in join()["error"]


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
