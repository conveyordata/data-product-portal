"""Tools to help a user with the portal itself: its docs, its setup and their own access."""

from dataclasses import asdict
from typing import Annotated, Any, Literal, Optional
from uuid import UUID

from fastmcp.dependencies import Depends
from pydantic import Field
from sqlalchemy.orm import Session

from app.assistant.docs import get_docs_index
from app.authorization.role_assignments.data_product.service import (
    RoleAssignmentService,
)
from app.authorization.role_assignments.enums import AssignmentFilter, DecisionStatus
from app.core.authz import Action, Authorization
from app.core.authz.resolvers import (
    DataProductResolver,
    OutputPortResolver,
    SubjectResolver,
)
from app.data_products.model import DataProduct
from app.data_products.output_ports.model import OutputPort
from app.data_products.service import DataProductService
from app.database.database import ensure_exists
from app.explorations.schema_response import Exploration
from app.explorations.service import ExplorationService
from app.groups.schema_response import GroupGet
from app.mcp.deps import get_mcp_authenticated_user, get_user_db_session
from app.technical_asset_configuration.service import PluginService
from app.users.model import User as UserModel
from app.users.schema import User
from app.users.service import UserService

_RESOURCES: dict[str, tuple[Any, type[SubjectResolver]]] = {
    "data_product": (DataProduct, DataProductResolver),
    "output_port": (OutputPort, OutputPortResolver),
}
_PERSON = {"id", "first_name", "last_name"}
_NAMED = {"id", "name", "data_product_id"}
_REQUEST: dict[str, Any] = {
    "id": True,
    "request_type": True,
    "decision": True,
    "status": True,
    "justification": True,
    "decision_note": True,
    "valid_from": True,
    "valid_until": True,
    "requested_on": True,
    "requested_by": _PERSON,
    "decided_by": _PERSON,
    "approved_by": _PERSON,
    "denied_by": _PERSON,
    "identity": {"id", "display_name", "first_name", "last_name", "type"},
    "role": {"name"},
    "data_product": _NAMED,
    "technical_asset": _NAMED,
    "output_port": _NAMED,
    "input_port": {
        "consuming_abstract_data_product_id": True,
        "consuming_abstract_data_product": {"name", "abstract_data_product_type"},
        "output_port": _NAMED,
        "renewal_status": True,
    },
}


def search_docs(
    query: str, limit: Annotated[int, Field(ge=1, le=10)] = 5
) -> dict[str, Any]:
    return {
        "sections": [
            asdict(section) for section in get_docs_index().search(query, limit)
        ]
    }


def get_current_user(
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    users = UserService(db)
    data_products = DataProductService(db).get_data_products(
        current_user=user, assignment_filter=AssignmentFilter.ONLY_ASSIGNED
    )
    explorations = ExplorationService(db).get_explorations(user.id)
    groups = users.get_groups(user.id)
    roles: dict[UUID, list[str]] = {}
    for identity_id in (user.id, *(group.id for group in groups)):
        for assignment in RoleAssignmentService(db).list_assignments(
            identity_id=identity_id, decision=DecisionStatus.APPROVED
        ):
            if assignment.role:
                roles.setdefault(assignment.data_product_id, []).append(
                    assignment.role.name
                )
    pending_actions = users.get_user_pending_actions(user)
    my_requests = users.get_user_requests(user, hide_old_inactive=True)
    return {
        "user": User.model_validate(user).model_dump(mode="json", include=_PERSON),
        "admin": Authorization().has_admin_role(user_id=user.id),
        "admin_expiry": user.admin_expiry.isoformat() if user.admin_expiry else None,
        "can_become_admin": user.can_become_admin,
        "groups": [
            GroupGet.model_validate(group).model_dump(
                mode="json", include={"id", "display_name"}
            )
            for group in groups
        ],
        "data_products": [
            {"id": str(dp.id), "name": dp.name, "roles": roles.get(dp.id, [])}
            for dp in data_products
        ],
        "can_create_data_products": _allowed(user, Action.GLOBAL__CREATE_DATAPRODUCT),
        "can_create_explorations": _allowed(user, Action.GLOBAL__CREATE_EXPLORATION),
        "explorations": [
            Exploration.model_validate(exploration).model_dump(
                mode="json", include={"id", "name", "namespace", "status"}
            )
            for exploration in explorations
        ],
        "pending_actions_count": len(pending_actions.pending_actions),
        "pending_actions": [
            _short_request(request, asked=True)
            for request in pending_actions.model_dump(
                mode="json",
                include={"pending_actions": {"__all__": _REQUEST}},
                exclude_none=True,
            )["pending_actions"]
        ],
        "my_requests_count": len(my_requests.my_requests),
        "my_requests": [
            _short_request(request, asked=False)
            for request in my_requests.model_dump(
                mode="json",
                include={"my_requests": {"__all__": _REQUEST}},
                exclude_none=True,
            )["my_requests"]
        ],
    }


def _short_request(request: dict[str, Any], asked: bool) -> dict[str, Any]:
    input_port = request.get("input_port") or {}
    output_port = request.get("output_port") or input_port.get("output_port")
    consumer = input_port.get("consuming_abstract_data_product") or request.get(
        "data_product"
    )
    data_product = request.get("data_product")
    who = request.get("identity") or request.get("requested_by") or {}
    decider = request.get("decided_by") or {}
    decision = request.get("decision") or request.get("status")
    short = {
        "id": request["id"] if asked or decision == "pending" else None,
        "type": request.get("request_type"),
        "decision": decision,
        "decision_note": request.get("decision_note"),
        "decided_by": " ".join(
            filter(None, [decider.get("first_name"), decider.get("last_name")])
        ),
        "output_port": output_port and output_port["name"],
        "for": consumer and consumer["name"],
        "technical_asset": (request.get("technical_asset") or {}).get("name"),
        "role": (request.get("role") or {}).get("name"),
        "requested_by": asked
        and (
            who.get("display_name")
            or " ".join(filter(None, [who.get("first_name"), who.get("last_name")]))
        ),
        "justification": asked and request.get("justification"),
        "valid_until": request.get("valid_until"),
        "renewal": input_port.get("renewal_status"),
        "link": (
            f"/marketplace/{output_port['data_product_id']}/datasets/{output_port['id']}"
            if output_port
            else data_product and f"/studio/{data_product['id']}"
        ),
    }
    return {key: value for key, value in short.items() if value}


def _allowed(user: UserModel, action: Action) -> bool:
    return Authorization().has_access(sub=str(user.id), dom="*", obj="*", act=action)


async def get_allowed_actions(
    resource_type: Literal["portal", "data_product", "output_port"],
    resource_id: Optional[UUID] = None,
    *,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    obj = parent = dom = "*"
    if resource_type == "portal":
        prefix = "GLOBAL__"
    else:
        if resource_id is None:
            raise ValueError(f"resource_id is required for a {resource_type}")
        model, resolver = _RESOURCES[resource_type]
        ensure_exists(resource_id, db, model)
        prefix = f"{resource_type.upper()}__"
        obj = str(resource_id)
        dom = await resolver._resolve_domain(db, obj)
        parent = await resolver._resolve_parent(db, obj)
    allowed: dict[bool, list[str]] = {True: [], False: []}
    for action in Action:
        if (
            action.name.startswith(prefix)
            and action != Action.GLOBAL__CREATE_OUTPUT_PORT
        ):
            is_allowed = Authorization().has_access(
                sub=str(user.id), dom=dom, obj=obj, parent=parent, act=action
            )
            allowed[is_allowed].append(action.name.removeprefix(prefix))
    return {"allowed": allowed[True], "not_allowed": allowed[False]}


def get_enabled_integrations(
    db: Session = Depends(get_user_db_session),
) -> dict[str, Any]:
    return {
        "integrations": [
            plugin.model_dump(
                mode="json",
                include={
                    "plugin",
                    "display_name",
                    "detailed_name",
                    "parent_platform",
                    "has_environments",
                    "not_configured",
                    "show_in_form",
                },
            )
            for plugin in PluginService(db).get_all_technical_assets_ui_metadata()
        ]
    }


def register_help_tools(mcp) -> None:
    mcp.tool(
        description="""
    Search the portal's user documentation: concepts, how-to guides, installation, roles and integrations.
    Use this for any question about what something means or how to do something in the portal.

    Args:
        query: The question or keywords, in English.
        limit: Maximum number of sections to return.

    Returns:
        The most relevant sections, each with its text and the URL to link to.
    """
    )(search_docs)

    mcp.tool(
        description="""
    Get who the current user is and what they have in this portal: admin status, groups,
    the Data Products they are a Member of and their roles there, the Explorations they own, the access requests
    they made (my_requests) and the requests waiting for their decision (pending_actions).
    Also tells whether they may create Data Products and Explorations.
    Use this for any question about 'me' or 'my'.
    """
    )(get_current_user)

    mcp.tool(
        description="""
    Get which actions the current user may and may not do: in the whole portal, or on one
    Data Product or Output Port. Use this for any question like 'can I ...' or 'why can't I ...'.

    Args:
        resource_type: 'portal', 'data_product' or 'output_port'.
        resource_id: UUID of the resource, required unless resource_type is 'portal'.
    """
    )(get_allowed_actions)

    mcp.tool(
        description="""
    List the integrations enabled in this portal, such as S3, Snowflake or Databricks.
    Integrations with show_in_form can be chosen as the type of a Technical Asset.
    """
    )(get_enabled_integrations)
