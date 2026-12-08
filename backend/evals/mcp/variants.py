"""The MCP server setups under evaluation. Every setup gets the same query_data tool."""

from functools import partial
from typing import Any

import httpx2
from fastmcp import FastMCP
from fastmcp.experimental.transforms.code_mode import CodeMode
from fastmcp.server.providers.openapi import MCPType
from fastmcp.server.transforms.tool_transform import ToolTransform
from fastmcp.tools.tool_transform import ArgTransformConfig, ToolTransformConfig

from evals.mcp import api_docs
from evals.mcp.curated_plus import INSTRUCTIONS as CURATED_PLUS_INSTRUCTIONS
from evals.mcp.curated_plus import register_curated_plus
from evals.mcp.data_tool import register_query_data

VARIANTS = {
    "curated": "The curated MCP server of the portal as it ships today.",
    "curated_plus": "Curated server plus tools for explorations, access requests "
    "and data models.",
    "openapi": "Every REST endpoint of the portal as a tool (FastMCP.from_fastapi).",
    "code_mode": "Every REST endpoint behind FastMCP CodeMode: search, get_schema "
    "and a Python sandbox that calls them.",
    "hybrid": "Curated plus tools directly, and every REST endpoint through CodeMode "
    "for everything else.",
    "code_mode_limited": "CodeMode over a consumer subset of ~25 REST endpoints, with "
    "the routes' own descriptions.",
    "code_mode_documented": "CodeMode over the same subset, with written descriptions, "
    "response schemas and server instructions.",
    "code_mode_documented_v2": "Second documentation draft: parameter notes, "
    "examples and a Python-only execute description.",
    "code_mode_documented_v3": "Third documentation draft: the second one with the "
    "ambiguous parameters renamed, e.g. id to exploration_id.",
    "code_mode_curated": "CodeMode over the curated plus tools.",
    "openapi_limited": "The REST endpoints agents may use as tools, with the routes' "
    "own descriptions.",
    "openapi_documented": "The same tools with written descriptions, renamed "
    "parameters and server instructions.",
    "openapi_all_documented": "Every REST endpoint as a tool, with the descriptions, "
    "renamed parameters and server instructions of openapi_documented.",
    "openapi_compact": "openapi_documented, searching for the 10 best matches by "
    "default instead of 100.",
}

HYBRID_INSTRUCTIONS = """
FULL PORTAL API
For anything the tools above do not cover, use api_search and api_get_schema to find
endpoints of the portal REST API and api_execute to call them from Python.
"""


def build_server(variant: str) -> FastMCP:
    from app.main import app
    from app.mcp.mcp import mcp as curated

    if variant == "curated":
        server = FastMCP("DataProductPortalMCP", instructions=curated.instructions)
        server.mount(curated)
    elif variant == "curated_plus":
        server = FastMCP(
            "DataProductPortalMCP",
            instructions=(curated.instructions or "") + CURATED_PLUS_INSTRUCTIONS,
        )
        server.mount(curated)
        register_curated_plus(server, app)
    elif variant in ("openapi", "code_mode"):
        server = _from_api(app, "DataProductPortalMCP")
    elif variant == "code_mode_limited":
        server = _from_api(app, "DataProductPortalMCP", api_docs.OPERATIONS)
    elif variant == "code_mode_documented":
        server = _from_api(
            app,
            "DataProductPortalMCP",
            api_docs.OPERATIONS,
            docs=api_docs.DOCS,
        )
    elif variant == "code_mode_documented_v2":
        server = _from_api(
            app,
            "DataProductPortalMCP",
            api_docs.OPERATIONS,
            docs=api_docs.DOCS_V2,
        )
    elif variant == "code_mode_documented_v3":
        server = _from_api(
            app,
            "DataProductPortalMCP",
            api_docs.OPERATIONS,
            docs=api_docs.DOCS_V3,
            instructions=api_docs.INSTRUCTIONS_V3,
        )
        server.add_transform(_renamed_arguments(api_docs.OPERATIONS))
    elif variant == "openapi_limited":
        server = _from_api(app, "DataProductPortalMCP", api_docs.AGENT_OPERATIONS)
    elif variant == "openapi_documented":
        server = _from_api(
            app,
            "DataProductPortalMCP",
            api_docs.AGENT_OPERATIONS,
            docs=api_docs.DOCS_V3,
            instructions=api_docs.AGENT_INSTRUCTIONS,
        )
        server.add_transform(_renamed_arguments(api_docs.AGENT_OPERATIONS))
    elif variant == "openapi_compact":
        server = _from_api(
            app,
            "DataProductPortalMCP",
            api_docs.AGENT_OPERATIONS,
            docs=api_docs.DOCS_COMPACT,
            instructions=api_docs.AGENT_INSTRUCTIONS,
        )
        server.add_transform(
            _renamed_arguments(
                api_docs.AGENT_OPERATIONS,
                {"search_output_ports": {"limit": api_docs.SEARCH_LIMIT}},
            )
        )
    elif variant == "openapi_all_documented":
        server = _from_api(
            app,
            "DataProductPortalMCP",
            docs=api_docs.DOCS_V3,
            instructions=api_docs.AGENT_INSTRUCTIONS,
        )
        server.add_transform(_renamed_arguments(api_docs.OPERATIONS))
    elif variant == "code_mode_curated":
        server = FastMCP(
            "DataProductPortalMCP",
            instructions=(curated.instructions or "") + CURATED_PLUS_INSTRUCTIONS,
        )
        server.mount(curated)
        register_curated_plus(server, app)
    elif variant == "hybrid":
        server = FastMCP(
            "DataProductPortalMCP",
            instructions=(curated.instructions or "")
            + CURATED_PLUS_INSTRUCTIONS
            + HYBRID_INSTRUCTIONS,
        )
        server.mount(curated)
        register_curated_plus(server, app)
        api = _from_api(app, "PortalAPI")
        api.add_transform(CodeMode())
        server.mount(api, namespace="api")
    else:
        raise ValueError(f"Unknown variant {variant}, choose from {list(VARIANTS)}")

    register_query_data(server)
    if variant == "code_mode_documented_v2":
        server.add_transform(CodeMode(execute_description=api_docs.EXECUTE_DESCRIPTION))
    elif variant == "code_mode_documented_v3":
        server.add_transform(
            CodeMode(execute_description=api_docs.EXECUTE_DESCRIPTION_V3)
        )
    elif variant.startswith("code_mode"):
        server.add_transform(CodeMode())
    return server


def _from_api(
    app: Any,
    name: str,
    operations: frozenset[str] | None = None,
    docs: dict[str, str] | None = None,
    instructions: str = api_docs.INSTRUCTIONS,
) -> FastMCP:
    """FastMCP.from_fastapi with optional limits and documentation.

    The API returns timestamps without a timezone, which fail the date-time format of
    the response schemas. Undocumented setups skip output validation; the documented
    one drops those formats so it can keep the response schemas as documentation.
    """
    spec = app.openapi()
    if docs:
        spec = _without_date_formats(spec)
    return FastMCP.from_openapi(
        spec,
        client=httpx2.AsyncClient(
            transport=httpx2.ASGITransport(app=app), base_url="http://fastapi"
        ),
        name=name,
        route_map_fn=partial(_only, operations) if operations else None,
        mcp_component_fn=partial(_document, docs) if docs else None,
        validate_output=bool(docs),
        instructions=instructions if docs else None,
    )


def _only(operations: frozenset[str], route: Any, mcp_type: MCPType) -> MCPType | None:
    return None if route.operation_id in operations else MCPType.EXCLUDE


def _renamed_arguments(
    operations: frozenset[str], defaults: dict[str, dict[str, int]] | None = None
) -> ToolTransform:
    arguments: dict[str, dict[str, ArgTransformConfig]] = {
        operation: {old: ArgTransformConfig(name=new) for old, new in renames.items()}
        for operation, renames in api_docs.RENAMED_ARGUMENTS.items()
        if operation in operations
    }
    for operation, values in (defaults or {}).items():
        arguments.setdefault(operation, {}).update(
            {name: ArgTransformConfig(default=value) for name, value in values.items()}
        )
    return ToolTransform(
        {
            operation: ToolTransformConfig(arguments=configs)
            for operation, configs in arguments.items()
        }
    )


def _document(docs: dict[str, str], route: Any, component: Any) -> None:
    if route.operation_id in docs:
        component.description = docs[route.operation_id]


def _without_date_formats(schema: Any) -> Any:
    if isinstance(schema, dict):
        return {
            key: _without_date_formats(value)
            for key, value in schema.items()
            if not (key == "format" and value in ("date-time", "date"))
        }
    if isinstance(schema, list):
        return [_without_date_formats(item) for item in schema]
    return schema
