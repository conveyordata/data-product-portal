from fastmcp import FastMCP

from app.core.logging import logger
from app.mcp.actions import ACTION_RULES, register_action_tools
from app.mcp.config import register_config_tools
from app.mcp.deps import get_auth_provider, initialize_models
from app.mcp.details import register_detail_tools
from app.mcp.help import register_help_tools
from app.mcp.loader import get_plugin_instructions, load_plugins
from app.mcp.permissions import register_permission_tools
from app.mcp.resources import register_resources
from app.mcp.search import register_search_tools

initialize_models()

_BASE_INSTRUCTIONS = (
    """
Portal for discovering and exploring data products and output ports.

CORE CONCEPTS:
- Output Ports = how a Data Product shares its data with consumers
- Data products = containers grouping related output ports and infrastructure
- Technical assets = underlying infrastructure
- Environments = deployment stages (prod, staging, dev)

═══════════════════════════════════════════════════════════════════════
TWO DISTINCT MODES OF OPERATION
═══════════════════════════════════════════════════════════════════════

MODE 1: DISCOVERY (Metadata Only — Fast, No Credentials Required)
──────────────────────────────────────────────────────────────────────
Tools for Discovery (no credentials needed):
- search_output_ports(query)      — find data (Output Ports)
- search_data_products(query)     — find data products
- get_output_port_details(id)     — one Output Port, its Data Product team and Technical Assets
- get_data_product_details(id)    — one Data Product, its Output Ports, Technical Assets and team
- get_data_product_analytics(id)  — what output ports a data product has
- get_marketplace_overview()      — high-level statistics
- get_environments()              — available environments

Tools for help with the portal itself (no credentials needed):
- search_docs(query)              — the user documentation: concepts and how-to guides
- get_current_user()              — the user's own products, access requests and admin status
- get_allowed_actions()           — what the user may do in the portal or on one resource
- get_enabled_integrations()      — integrations enabled in this portal

Doing something in the portal (the user saves every form themselves):
"""
    + ACTION_RULES
    + """
MODE 2: DATA QUERIES (Actual Data — Requires Credentials)
──────────────────────────────────────────────────────────────────────
DATA QUERY FLOW — Steps 1–3 (common to all plugins)

Step 1: DISCOVER THE DATA
  search_output_ports("user's query")

Step 2: GET THE CONSUMING DATA PRODUCTS 🔑
  get_consuming_products(output_port_id, data_product_id)
  → the consuming Data Products are typically your access path to query the data

Step 3: DETERMINE ENVIRONMENT
  Call get_environments() if the user didn't specify one.

Steps 4+ are provided by the active data-access plugins.

═══════════════════════════════════════════════════════════════════════
GENERAL RULES
═══════════════════════════════════════════════════════════════════════
✓ Route to Discovery mode for metadata questions (no credentials needed)
✓ ALWAYS look up the consuming Data Products with get_consuming_products
✓ TRY CONSUMING DATA PRODUCTS FIRST — most common access pattern
✗ Don't request credentials for pure metadata questions
"""
)

mcp = FastMCP(
    name="DataProductPortalMCP",
    instructions=_BASE_INSTRUCTIONS,
    auth=get_auth_provider(),
)

register_search_tools(mcp)
register_detail_tools(mcp)
register_config_tools(mcp)
register_resources(mcp)
register_permission_tools(mcp)
register_help_tools(mcp)
register_action_tools(mcp)

registered_plugins = load_plugins(mcp)
mcp.instructions = _BASE_INSTRUCTIONS + get_plugin_instructions(registered_plugins)

logger.info(
    "[MCP] Server ready. Active plugins: "
    + str([p.name for p in registered_plugins if p.mcp_instructions])
)
