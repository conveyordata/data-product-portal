from typing import Any
from uuid import UUID

from fastmcp.dependencies import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.abstract_data_product.input_ports.enums import InputPortStatus
from app.abstract_data_product.input_ports.model import InputPort
from app.authorization.role_assignments.enums import AssignmentFilter
from app.data_products.output_ports.service import OutputPortService
from app.data_products.service import DataProductService
from app.explorations.service import ExplorationService
from app.mcp.deps import get_mcp_authenticated_user, get_user_db_session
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
    own = {
        product.id
        for product in DataProductService(db).get_data_products(
            current_user=user, assignment_filter=AssignmentFilter.ONLY_ASSIGNED
        )
    } | {
        exploration.id
        for exploration in ExplorationService(db).get_explorations(user.id)
    }
    return {
        "action": {
            "kind": "request_access",
            "output_port_id": str(output_port.id),
            "data_product_id": str(output_port.data_product_id),
            "title": output_port.name,
            "access_modes": [
                {"id": str(mode.id), "name": mode.name}
                for mode in output_port.access_modes
            ],
            "linked_consumer_ids": sorted(
                str(consumer_id)
                for consumer_id in db.scalars(
                    select(InputPort.consuming_abstract_data_product_id).where(
                        InputPort.output_port_id == output_port.id,
                        InputPort.status.in_(
                            [InputPortStatus.PENDING, InputPortStatus.APPROVED]
                        ),
                    )
                )
                if consumer_id in own
            ),
        },
        "url": _portal_url(
            f"/marketplace/{output_port.data_product_id}/datasets/{output_port.id}"
        ),
        "next_step": "Nothing has been requested yet: the user requests access themselves. "
        "In the portal's own assistant they get a form for it in the chat; anywhere else, "
        "send them to the url.",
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
            "request_id": str(request.id),
            "title": _request_title(request),
        },
        "url": _portal_url("/studio?tab=pending-requests"),
        "next_step": "Nothing has been decided yet: the user approves or denies it themselves. "
        "In the portal's own assistant they get a button for it in the chat; anywhere else, "
        "send them to the url.",
    }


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


def register_action_tools(mcp) -> None:
    mcp.tool(
        description="""
    Propose an access request for one output port. This requests nothing: the user gets a
    form in the chat where they choose the data product or exploration it is for, write the
    business justification and submit it themselves.
    Use when the user wants access to an output port they found.
    Args:
        output_port_id: UUID obtained from search_data_products or get_output_port_details.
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
