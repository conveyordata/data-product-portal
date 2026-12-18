"""Short, named results for agents: names instead of nested objects, plus the Portal page to link."""

from typing import Any, cast
from uuid import UUID

from sqlalchemy.orm import Session

from app.authorization.role_assignments.data_product.service import (
    RoleAssignmentService,
)
from app.authorization.role_assignments.enums import DecisionStatus
from app.data_products.schema_response import GetDataProductsResponseItem
from app.search_output_ports.schema_response import SearchOutputPortsResponseItem


def output_port_link(data_product_id: Any, output_port_id: Any) -> str:
    return f"/marketplace/{data_product_id}/datasets/{output_port_id}"


def data_product_link(data_product_id: Any) -> str:
    return f"/studio/{data_product_id}"


def _name(value: Any) -> Any:
    return value.get("name") if isinstance(value, dict) else value


def output_port_item(output_port: Any) -> dict[str, Any]:
    item = SearchOutputPortsResponseItem.model_validate(output_port).model_dump(
        mode="json"
    )
    return {
        "id": item["id"],
        "name": item["name"],
        "description": item["description"],
        "data_product": item["data_product_name"],
        "data_product_id": item["data_product_id"],
        "access_type": _name(item["access_type"]),
        "domain": _name(item["domain"]),
        "lifecycle": _name(item["lifecycle"]),
        "quality_status": item["quality_status"],
        "consumers": item["abstract_data_product_count"],
        "link": output_port_link(item["data_product_id"], item["id"]),
    }


def data_product_item(data_product: Any) -> dict[str, Any]:
    item = GetDataProductsResponseItem.model_validate(data_product).model_dump(
        mode="json"
    )
    return {
        "id": item["id"],
        "name": item["name"],
        "description": item["description"],
        "domain": _name(item["domain"]),
        "data_product_type": _name(item["type"]),
        "lifecycle": _name(item["lifecycle"]),
        "link": data_product_link(item["id"]),
    }


def team(db: Session, data_product_id: UUID) -> list[dict[str, Any]]:
    members = []
    for assignment in RoleAssignmentService(db).list_assignments(
        data_product_id=data_product_id, decision=DecisionStatus.APPROVED
    ):
        who = cast("Any", assignment).identity
        member = (
            {
                "name": f"{getattr(who, 'first_name', '')} {getattr(who, 'last_name', '')}",
                "email": getattr(who, "email", None),
            }
            if who.type == "user"
            else {"name": getattr(who, "display_name", None), "kind": who.type}
        )
        members.append(
            member | {"role": assignment.role.name if assignment.role else None}
        )
    return members
