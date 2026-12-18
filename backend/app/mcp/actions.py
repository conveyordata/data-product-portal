from typing import Any, Literal, Optional
from uuid import UUID

from fastmcp.dependencies import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authorization.role_assignments.data_product.model import (
    DataProductRoleAssignment,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.configuration.data_product_lifecycles.model import DataProductLifecycle
from app.configuration.data_product_types.model import DataProductType
from app.configuration.domains.model import Domain
from app.core.authz import Action
from app.data_products.output_ports.service import OutputPortService
from app.data_products.service import DataProductService
from app.data_products.technical_assets.service import TechnicalAssetService
from app.explorations.service import ExplorationService
from app.mcp.deps import get_mcp_authenticated_user, get_user_db_session
from app.mcp.help import _allowed, get_allowed_actions
from app.settings import settings
from app.users.model import User as UserModel
from app.users.schema_response import InputPortRequest
from app.users.service import UserService


def propose_access_request(
    output_port_id: str,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    output_port = OutputPortService(db).get_output_port(
        id=UUID(output_port_id), user=user
    )
    return {
        "action": {
            "kind": "request_access",
            "title": f"Request access to {output_port.name}",
            "path": "/marketplace/cart",
            "output_port_id": str(output_port.id),
            "data_product_id": str(output_port.data_product_id),
        },
        "url": _portal_url(
            f"/marketplace/{output_port.data_product_id}/datasets/{output_port.id}"
        ),
        "next_step": "Nothing has been requested yet: the user requests access themselves. "
        "In the portal's own assistant they get a button that puts it in their cart, where they "
        "choose an existing or new Data Product or Exploration and write the business "
        "justification; anywhere else, send them to the url.",
    }


def propose_review(
    request_id: str,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    pending = UserService(db).get_user_pending_actions(user).pending_actions
    request = next((item for item in pending if str(item.id) == request_id), None)
    if request is None:
        return {"error": "This request is not waiting for this user's decision"}
    return {
        "action": {
            "kind": "review_request",
            "title": _request_title(request),
            "path": "/studio?tab=pending-requests",
            "request_id": str(request.id),
        },
        "url": _portal_url("/studio?tab=pending-requests"),
        "next_step": "Nothing has been decided yet: the user approves or denies it themselves. "
        "In the portal's own assistant they get a button that opens it; anywhere else, "
        "send them to the url.",
    }


Form = Literal[
    "create_data_product",
    "edit_data_product",
    "edit_exploration",
    "create_output_port",
    "edit_output_port",
    "create_technical_asset",
    "edit_technical_asset",
    "link_technical_asset",
    "add_team_member",
    "join_team",
    "post_announcement",
]


async def propose_form(
    form: Form,
    data_product_id: Optional[str] = None,
    exploration_id: Optional[str] = None,
    output_port_id: Optional[str] = None,
    technical_asset_id: Optional[str] = None,
    user_id: Optional[str] = None,
    name: Optional[str] = None,
    description: Optional[str] = None,
    title: Optional[str] = None,
    message: Optional[str] = None,
    domain: Optional[str] = None,
    data_product_type: Optional[str] = None,
    status: Optional[str] = None,
    owners: Optional[list[str]] = None,
    db: Session = Depends(get_user_db_session),
    user: UserModel = Depends(get_mcp_authenticated_user),
) -> dict[str, Any]:
    chosen: dict[str, Any] = {}
    if (domain or data_product_type or status) and form not in (
        "create_data_product",
        "edit_data_product",
    ):
        return {"error": "Domain, type and status only exist on a Data Product form."}
    if owners and form != "create_data_product":
        return {
            "error": "Owners can only be filled in when creating a Data Product. "
            "To add someone to an existing team, use add_team_member."
        }
    for key, model, label, value in (
        ("domain_id", Domain, "domain", domain),
        ("type_id", DataProductType, "Data Product type", data_product_type),
        ("lifecycle_id", DataProductLifecycle, "status", status),
    ):
        if value:
            items: list[Any] = list(db.scalars(select(model)).all())
            match = next(
                (i for i in items if i.name.lower() == value.strip().lower()), None
            )
            if not match:
                names = ", ".join(sorted(i.name for i in items))
                return {
                    "error": f"There is no {label} '{value}'. Ask the user which of these: {names}."
                }
            chosen[key] = str(match.id)
    if owners:
        people = db.scalars(select(UserModel)).all()
        chosen["owners"] = []
        for owner in owners:
            wanted = owner.strip().lower()
            person = user if wanted == "me" else None
            for candidate in people:
                full_name = f"{candidate.first_name} {candidate.last_name}".lower()
                if not person and wanted in (candidate.email.lower(), full_name):
                    person = candidate
            if not person:
                return {
                    "error": f"There is no user '{owner}'. Ask the user for their full name or email."
                }
            chosen["owners"].append(str(person.id))
    port = asset = product = exploration = member = None
    if output_port_id:
        port = OutputPortService(db).get_output_port(id=UUID(output_port_id), user=user)
        data_product_id = str(port.data_product_id)
    if technical_asset_id:
        asset = TechnicalAssetService(db).get_technical_asset_by_id(
            UUID(technical_asset_id)
        )
        if port and asset.owner_id != port.data_product_id:
            return {"error": "This Technical Asset belongs to another Data Product"}
        data_product_id = str(asset.owner_id)
    if data_product_id:
        product = DataProductService(db).get_data_product(UUID(data_product_id))
    if exploration_id:
        exploration = ExplorationService(db).get_exploration(UUID(exploration_id), user)
    if user_id:
        member = db.get(UserModel, UUID(user_id))
    if product and form in ("add_team_member", "join_team"):
        refusal = await _team_refusal(form, product.id, db, user)
        if refusal:
            return {"error": refusal}
    studio = f"/studio/{data_product_id}"
    port_page = f"{studio}/output-port/{output_port_id}"

    forms = {
        "create_data_product": (True, "Create a Data Product", "/studio/new"),
        "edit_data_product": (
            product,
            f"Edit {_name(product)}",
            f"{studio}/edit",
        ),
        "edit_exploration": (
            exploration,
            f"Edit {_name(exploration)}",
            f"/studio/exploration/{exploration_id}/edit",
        ),
        "create_output_port": (
            product,
            f"Add an Output Port to {_name(product)}",
            f"{studio}?tab=outputs",
        ),
        "edit_output_port": (port, f"Edit {_name(port)}", f"{port_page}/edit"),
        "create_technical_asset": (
            product,
            f"Add a Technical Asset to {_name(product)}",
            f"{studio}?tab=outputs",
        ),
        "edit_technical_asset": (
            asset,
            f"Edit {_name(asset)}",
            f"{studio}/{technical_asset_id}/edit",
        ),
        "link_technical_asset": (
            port and asset,
            f"Link {_name(asset)} to {_name(port)}",
            f"{studio}?tab=outputs",
        ),
        "add_team_member": (
            member and product,
            (f"Add {_name(member)} to the team of {_name(port or product)}"),
            f"{port_page}?tab=team" if port else f"{studio}?tab=team",
        ),
        "join_team": (product, f"Ask to join the team of {_name(product)}", studio),
        "post_announcement": (
            port,
            f"Post an announcement on {_name(port)}",
            f"{port_page}?tab=announcements",
        ),
    }
    found, label, path = forms[form]
    if not found:
        return {
            "error": "Give the ids of the items this form belongs to, "
            "found with the other tools"
        }
    given = {
        "name": name,
        "description": description,
        "title": title,
        "message": message,
        **chosen,
    }
    if form == "link_technical_asset":
        given |= {
            "output_port_id": output_port_id,
            "technical_asset_id": technical_asset_id,
        }
    if form == "add_team_member":
        given["user_id"] = user_id
    return {
        "action": {
            "kind": form,
            "title": label,
            "path": path,
            "prefill": {key: value for key, value in given.items() if value},
        },
        "url": _portal_url(path),
        "next_step": "Nothing has been saved: the user opens the form, fills in what is still "
        "empty and saves it themselves. In the portal's own assistant they get a button that "
        "opens the form; anywhere else, send them to the url.",
    }


async def _team_refusal(
    form: Form, data_product_id: UUID, db: Session, user: UserModel
) -> Optional[str]:
    if form == "add_team_member":
        actions = await get_allowed_actions(
            "data_product", data_product_id, db=db, user=user
        )
        if "CREATE_USER" not in actions["allowed"]:
            return (
                "Only team members whose role allows it can add people to this team. "
                "To join it yourself, use join_team; otherwise ask the team's owner."
            )
        return None
    assignment = db.scalar(
        select(DataProductRoleAssignment).where(
            DataProductRoleAssignment.data_product_id == data_product_id,
            DataProductRoleAssignment.identity_id == user.id,
            DataProductRoleAssignment.decision.in_(
                [DecisionStatus.APPROVED, DecisionStatus.PENDING]
            ),
        )
    )
    if assignment:
        return (
            "The user is already on this team"
            if assignment.decision == DecisionStatus.APPROVED
            else "The user already asked to join this team; the team's owners decide"
        )
    if not _allowed(user, Action.GLOBAL__REQUEST_DATAPRODUCT_ACCESS):
        return "This user may not ask to join teams; an admin can help"
    return None


def _name(item: Any) -> str:
    if isinstance(item, UserModel):
        return f"{item.first_name} {item.last_name}"
    return getattr(item, "name", "")


def _request_title(request: Any) -> str:
    if isinstance(request, InputPortRequest):
        port = request.input_port
        return (
            f"{port.consuming_abstract_data_product.name} requests access to "
            f"{port.output_port.name}"
        )
    return "A request waiting for your decision"


def _portal_url(path: str) -> str:
    return f"{settings.HOST.rstrip('/')}{path}"


ACTION_RULES = """- When the user wants access to an Output Port, call propose_access_request for it. That shows a
  button that puts it in their cart: say they choose an existing or new Data Product or Exploration and
  write the business justification there. Never say access was requested or granted.
- When the user wants to approve or deny a request waiting for their decision, call propose_review with
  its id from the pending actions. That shows the user the request: they decide there. Never
  say it was approved or denied.
- When the user wants to create or change a Data Product, Output Port or Technical Asset, link a
  Technical Asset to an Output Port, add someone to a team or post an announcement, call propose_form,
  also when they only ask how to do it. It shows the user the form. Fill in only
  what the user said and the ids of the items they mean; never guess or default a value. Say what is
  filled in and that they complete and save the form themselves. Never say it was saved.
- When the goal takes several steps, such as a new Data Product, then an Output Port, then linking a
  Technical Asset, list the steps, open the form of the first step that can be done now, and say you
  will open the next form once it is saved.
"""


def register_action_tools(mcp) -> None:
    mcp.tool(
        description="""
    Propose an access request for one output port. This requests nothing: the user gets a
    form in the chat where they choose the data product or exploration it is for, write the
    business justification and submit it themselves.
    Use when the user wants access to an output port they found.
    Args:
        output_port_id: id of the Output Port, from search_output_ports or get_data_product_details.
    """,
        annotations={"readOnlyHint": True},
    )(propose_access_request)
    mcp.tool(
        description="""
    Propose to review one request that waits for the user's decision, such as an access request
    to an output port they own. This decides nothing: the user gets the request in the chat with
    a button to open it, and approves or denies it themselves.
    Args:
        request_id: id of one of the pending_actions returned by get_current_user.
    """,
        annotations={"readOnlyHint": True},
    )(propose_review)

    mcp.tool(
        description="""
    Propose a portal form, pre-filled. This saves nothing: the user gets a button that opens the
    form on its own page, fills in the rest and saves it themselves.
    Propose it as soon as the user wants to create or change one of these, or asks how to, and
    may: do not ask for the fields first, the form asks for them.
    Fill in ONLY what the user said in this conversation, word for word, and the ids of the items
    they mean, found with the other tools. Never guess, infer or default any value; leave
    everything else out.
    Args:
        form: create_data_product, edit_data_product (data_product_id), edit_exploration
            (exploration_id), create_output_port
            (data_product_id), edit_output_port (output_port_id), create_technical_asset
            (data_product_id), edit_technical_asset (technical_asset_id), link_technical_asset
            (output_port_id and technical_asset_id), add_team_member (user_id and data_product_id
            or output_port_id; only for someone whose role lets them add people), join_team
            (data_product_id; the user asks to join the team themselves and its owners approve),
            post_announcement (output_port_id).
        There is no form to create an Exploration: an Exploration is created in the cart while
        requesting access to an Output Port, so use propose_access_request and say to choose
        "new Exploration" there. Never open a Data Product form for an Exploration.
        name: the name the user gave.
        description: the description the user gave.
        title: the announcement title the user gave.
        message: the announcement message the user gave.
        domain, data_product_type, status: the names the user gave, for a Data Product form.
        owners: the full names or emails of the owners the user named, for a Data Product form;
            "me" is the current user.
    """,
        annotations={"readOnlyHint": True},
    )(propose_form)
