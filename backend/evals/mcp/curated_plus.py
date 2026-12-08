"""Candidate tools that fill the gaps of the curated MCP server: explorations,
access requests, and the published data model of an output port. Agents may request
access; deciding on requests stays with people in the portal.

They call the portal REST API in-process, so authorization and side effects
are exactly those of the API.
"""

import re
from typing import Annotated, Any, Optional

import httpx
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from pydantic import Field

INSTRUCTIONS = """

EXPLORATIONS AND ACCESS
- get_my_explorations(): your explorations and the access each one has or requested.
- request_access(output_port_ids, justification, ...): request access for an existing
  exploration, or create a new exploration with the request.
- get_access_requests(): the access requests you made, with their status.
- get_output_port_data_model(output_port_id): tables, columns and curated queries.
- query_data(exploration, query): read-only SQL with the access of one of your explorations.
"""


def register_curated_plus(mcp: FastMCP, app: Any) -> None:
    client = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://portal"
    )

    async def call(method: str, path: str, **kwargs: Any) -> Any:
        response = await client.request(method, f"/api/v2{path}", **kwargs)
        if response.is_error:
            raise ToolError(f"{response.status_code}: {response.text}")
        return response.json() if response.content else None

    async def output_port(output_port_id: str) -> dict[str, Any]:
        found = await call("GET", "/search/output_ports", params={"limit": 1000})
        for port in found["output_ports"]:
            if port["id"] == output_port_id:
                return port
        raise ToolError(f"Output port {output_port_id} not found")

    @mcp.tool(
        description="List your explorations, with for each one the output ports it "
        "has access to or requested access to and the status of each request."
    )
    async def get_my_explorations() -> dict[str, Any]:
        me = await call("GET", "/users/current")
        explorations = await call(
            "GET", "/explorations", params={"filter_to_user_with_assigment": me["id"]}
        )
        return {
            "explorations": [
                {
                    "id": exploration["id"],
                    "name": exploration["name"],
                    "namespace": exploration["namespace"],
                    "description": exploration["description"],
                    "domain": exploration["domain"]["name"],
                    "input_ports": [
                        _input_port(port)
                        for port in (
                            await call(
                                "GET", f"/explorations/{exploration['id']}/input_ports"
                            )
                        )["input_ports"]
                    ],
                }
                for exploration in explorations["explorations"]
            ]
        }

    @mcp.tool(
        description="Request access to output ports for an exploration. Pass "
        "exploration_id to add the request to one of your explorations, or "
        "new_exploration_name to create a new exploration with this request. Access "
        "to unrestricted output ports is approved immediately, other requests wait "
        "for an owner of the output port."
    )
    async def request_access(
        output_port_ids: Annotated[list[str], Field(min_length=1)],
        justification: Annotated[
            str, Field(description="Why you need the data, shown to the owners.")
        ],
        exploration_id: Optional[str] = None,
        new_exploration_name: Optional[str] = None,
        new_exploration_description: Optional[str] = None,
    ) -> dict[str, Any]:
        requested = [{"output_port_id": port_id} for port_id in output_port_ids]
        if exploration_id:
            await call(
                "POST",
                f"/explorations/{exploration_id}/input_ports",
                json={"output_ports": requested, "justification": justification},
            )
        elif new_exploration_name:
            first_port = await output_port(output_port_ids[0])
            created = await call(
                "POST",
                "/explorations",
                json={
                    "name": new_exploration_name,
                    "namespace": _slug(new_exploration_name),
                    "description": new_exploration_description or justification,
                    "domain_id": first_port["domain"]["id"],
                    "input_ports": {
                        "output_ports": requested,
                        "justification": justification,
                    },
                },
            )
            exploration_id = created["id"]
        else:
            raise ToolError("Pass exploration_id or new_exploration_name")
        ports = await call("GET", f"/explorations/{exploration_id}/input_ports")
        return {
            "exploration_id": exploration_id,
            "input_ports": [_input_port(port) for port in ports["input_ports"]],
        }

    @mcp.tool(
        description="List the access requests you made, with their status and who "
        "decided them."
    )
    async def get_access_requests() -> dict[str, Any]:
        mine = await call("GET", "/users/current/my_requests")
        return {"my_requests": [_request(r) for r in mine["my_requests"]]}

    @mcp.tool(
        description="Get the published data model of an output port: its tables "
        "with their physical names and columns, and its curated example queries."
    )
    async def get_output_port_data_model(output_port_id: str) -> dict[str, Any]:
        port = await output_port(output_port_id)
        base = f"/data_products/{port['data_product_id']}/output_ports/{output_port_id}"
        contract = await call("GET", f"{base}/data_contract")
        queries = await call("GET", f"{base}/curated_queries")
        return {
            "output_port": port["name"],
            "tables": [
                {
                    "name": table["name"],
                    "physical_name": table.get("physical_name"),
                    "description": table.get("description"),
                    "columns": [
                        {
                            "name": column["name"],
                            "type": column.get("physical_type"),
                            "description": column.get("description"),
                        }
                        for column in table.get("properties") or []
                    ],
                }
                for table in contract.get("schema_objects", [])
            ],
            "curated_queries": queries.get("curated_queries", []),
        }


def _input_port(port: dict[str, Any]) -> dict[str, Any]:
    request = port.get("current_request") or {}
    output_port = port["output_port"]
    return {
        "output_port_id": port["output_port_id"],
        "output_port": output_port["name"],
        "data_product_id": output_port["data_product_id"],
        "access_type": output_port["access_type"]["name"],
        "status": port["status"],
        "decided_by": (request.get("decided_by") or {}).get("email"),
        "valid_until": request.get("valid_until"),
    }


def _request(request: dict[str, Any]) -> dict[str, Any]:
    summary = {
        "request_type": request.get("request_type"),
        "decision": request.get("decision"),
        "justification": request.get("justification"),
        "requested_by": (request.get("requested_by") or {}).get("email"),
        "decided_by": (request.get("decided_by") or {}).get("email"),
    }
    if input_port := request.get("input_port"):
        consumer = input_port["consuming_abstract_data_product"]
        summary |= {
            "consumer_id": input_port["consuming_abstract_data_product_id"],
            "consumer": consumer["name"],
            "consumer_type": consumer["abstract_data_product_type"],
            "output_port_id": input_port["output_port_id"],
            "output_port": input_port["output_port"]["name"],
            "access_type": input_port["output_port"]["access_type"]["name"],
        }
    return summary


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
