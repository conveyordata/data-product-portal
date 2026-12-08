"""A consumer subset of the portal REST API, with the documentation the routes lack.

The routes' own descriptions are just their operation ids in words, e.g. "Get Output
Port". DOCS stands in for writing proper docstrings on those routes.
"""

_CONCEPTS = """
Data Product Portal API, acting as the signed-in user.

CONCEPTS
- Output port: a published dataset of a data product. Most output port endpoints need
  both its id and its data_product_id; search_output_ports returns both.
- Exploration: a personal workspace through which a user gets access to output ports.
  Access is requested per output port; the result is called an input port. Unrestricted
  output ports are approved at once, Restricted ones wait for an owner of the output port.
- query_data(exploration, query) runs read-only SQL with the access of one of your
  explorations. Table names are the physical_name of the tables in get_output_port_schema.
"""

INSTRUCTIONS = (
    _CONCEPTS
    + """
COMMON TASKS
- Find data: search_output_ports, then get_output_port_schema for its tables and columns.
- Get access: create_exploration with input_ports, or request_input_ports_for_exploration
  to add output ports to an exploration you already have.
- Answer a question with data: get_current_user, get_explorations with
  filter_to_user_with_assigment set to your user id, get_exploration_input_ports,
  get_output_port_schema, then query_data.
- Follow up on access: get_user_requests for your requests, get_user_pending_actions for
  requests waiting for your decision, list_output_port_role_assignments for the owners
  who can decide.
- Decide as owner: approve_output_port_as_input_port or deny_output_port_as_input_port,
  with consuming_data_product_id set to the requesting exploration or data product.
"""
)

DOCS = {
    "search_output_ports": "Search output ports (published datasets) by meaning. "
    "Leave query empty to list all you can see. Returns per output port its id, "
    "data_product_id, data_product_name, name, description, access_type (Unrestricted, "
    "Restricted or Private) and domain.",
    "get_output_port": "Get one output port: description, access type, its long-form "
    "about text (documentation and usage notes from the owners) and its technical "
    "assets, such as the database schema it lives in.",
    "get_output_port_schema": "Get the published data model of an output port: its "
    "tables with physical_name (use it in SQL), and per column its type and description.",
    "get_output_port_curated_queries": "Get example SQL queries the owners of an output "
    "port published for common questions.",
    "get_latest_data_quality_summary_for_output_port": "Get the latest data quality "
    "result of an output port, overall and per table.",
    "get_data_product_output_ports": "List the output ports of a data product.",
    "get_data_product": "Get a data product: description, domain, lifecycle and its "
    "long-form about text.",
    "get_domains": "List the domains (business areas) with their ids. Creating an "
    "exploration needs a domain id.",
    "get_input_ports_for_output_port": "List who consumes an output port: the data "
    "products and explorations with access or a pending request, with request status.",
    "list_output_port_role_assignments": "List the roles users have on output ports. "
    "Filter on output_port_id; users with the Owner role decide on access requests.",
    "get_current_user": "Get the signed-in user, including the user id.",
    "get_explorations": "List explorations. Set filter_to_user_with_assigment to your "
    "user id to list only yours.",
    "get_exploration": "Get one exploration.",
    "get_exploration_input_ports": "List the output ports an exploration has access to "
    "or requested, with the status of each request (pending, approved, denied).",
    "create_exploration": "Create an exploration owned by you. Needs name, namespace "
    "(lowercase, hyphens), description and domain_id. Pass input_ports "
    "({output_ports: [{output_port_id}], justification}) to request access in the same "
    "call. Returns the exploration id.",
    "request_input_ports_for_exploration": "Request access to more output ports for an "
    "exploration you own. Body: {output_ports: [{output_port_id}], justification}.",
    "renew_input_port_for_exploration": "Renew time-bound access of an exploration to an "
    "output port before it expires.",
    "cancel_input_port_for_exploration": "Cancel a pending access request of an "
    "exploration.",
    "revoke_input_port_for_exploration": "Give up the access of an exploration to an "
    "output port.",
    "get_user_requests": "List the access requests you made, with their decision and "
    "who decided.",
    "get_user_pending_actions": "List the requests waiting for your decision as owner. "
    "An input port request names the requesting exploration or data product "
    "(consuming_abstract_data_product_id) and the output port with its data_product_id.",
    "approve_output_port_as_input_port": "Approve a pending request to access an output "
    "port you own. Path: data_product_id and output_port_id of the output port. Body: "
    "consuming_data_product_id, the id of the requesting exploration or data product.",
    "deny_output_port_as_input_port": "Deny a pending request to access an output port "
    "you own. Body: consuming_data_product_id and a decision_note explaining why.",
}

OPERATIONS = frozenset(DOCS)

# Second draft, written after the first one: code mode only shows parameter names, and
# the model wrote JavaScript or guessed what a bare `id` was.
EXECUTE_DESCRIPTION = """Run Python (not JavaScript) and return a result.

Call portal tools with `await call_tool(name, params)`, where params is a dict with the
parameter names get_schema shows, and use `return` for the value you want to see.
Chain several calls in one block, for example:

found = await call_tool("search_output_ports", {"query": "orders"})
port = found["output_ports"][0]
model = await call_tool(
    "get_output_port_schema", {"data_product_id": port["data_product_id"], "id": port["id"]}
)
return [table["physical_name"] for table in model["schema_objects"]]
"""

_EXPLORATION_ID = " Parameter `id` is the exploration id."
_OUTPUT_PORT_ID = " Parameter `id` is the output port id, `data_product_id` the id of its data product."

PARAMETER_NOTES = {
    "get_output_port": _OUTPUT_PORT_ID,
    "get_output_port_schema": _OUTPUT_PORT_ID,
    "get_output_port_curated_queries": _OUTPUT_PORT_ID,
    "get_latest_data_quality_summary_for_output_port": _OUTPUT_PORT_ID,
    "get_data_product": " Parameter `id` is the data product id.",
    "get_exploration": _EXPLORATION_ID,
    "get_exploration_input_ports": _EXPLORATION_ID,
    "renew_input_port_for_exploration": _EXPLORATION_ID,
    "cancel_input_port_for_exploration": _EXPLORATION_ID,
    "revoke_input_port_for_exploration": _EXPLORATION_ID,
    "get_explorations": " `filter_to_user_with_assigment` takes a user id, not a boolean.",
    "create_exploration": ' Example params: {"name": "Churn", "namespace": "churn", '
    '"description": "...", "domain_id": "...", "input_ports": {"output_ports": '
    '[{"output_port_id": "..."}], "justification": "..."}}.',
    "request_input_ports_for_exploration": _EXPLORATION_ID
    + ' Example params: {"id": "...", "output_ports": [{"output_port_id": "..."}], '
    '"justification": "..."}.',
    "approve_output_port_as_input_port": ' Example params: {"data_product_id": "...", '
    '"output_port_id": "...", "consuming_data_product_id": "..."}.',
}

DOCS_V2 = {
    operation: doc + PARAMETER_NOTES.get(operation, "")
    for operation, doc in DOCS.items()
}

# Third draft: the model kept passing exploration_id where the route says id, whatever
# the description said, so this one renames the ambiguous parameters instead.
RENAMED_ARGUMENTS = {
    "get_output_port": {"id": "output_port_id"},
    "get_output_port_schema": {"id": "output_port_id"},
    "get_output_port_curated_queries": {"id": "output_port_id"},
    "get_latest_data_quality_summary_for_output_port": {"id": "output_port_id"},
    "get_data_product": {"id": "data_product_id"},
    "get_exploration": {"id": "exploration_id"},
    "get_exploration_input_ports": {"id": "exploration_id"},
    "request_input_ports_for_exploration": {"id": "exploration_id"},
    "renew_input_port_for_exploration": {"id": "exploration_id"},
    "cancel_input_port_for_exploration": {"id": "exploration_id"},
    "revoke_input_port_for_exploration": {"id": "exploration_id"},
    "get_explorations": {"filter_to_user_with_assigment": "user_id"},
}

INSTRUCTIONS_V3 = INSTRUCTIONS.replace("filter_to_user_with_assigment", "user_id")
EXECUTE_DESCRIPTION_V3 = EXECUTE_DESCRIPTION.replace(
    '"id": port["id"]', '"output_port_id": port["id"]'
)
DOCS_V3 = DOCS | {
    "get_explorations": "List explorations. Set user_id to your user id to list only "
    "yours.",
    "create_exploration": DOCS["create_exploration"]
    + PARAMETER_NOTES["create_exploration"],
    "request_input_ports_for_exploration": DOCS["request_input_ports_for_exploration"]
    + ' Example params: {"exploration_id": "...", "output_ports": [{"output_port_id": '
    '"..."}], "justification": "..."}.',
    "approve_output_port_as_input_port": DOCS["approve_output_port_as_input_port"]
    + PARAMETER_NOTES["approve_output_port_as_input_port"],
}

# What agents may do: request access, never decide on it (ADR 0027). These endpoints
# decide on access, end it, or list the requests waiting for an owner's decision.
DECIDING_OPERATIONS = frozenset(
    {
        "approve_output_port_as_input_port",
        "deny_output_port_as_input_port",
        "revoke_input_port_for_exploration",
        "cancel_input_port_for_exploration",
        "get_user_pending_actions",
    }
)
AGENT_OPERATIONS = OPERATIONS - DECIDING_OPERATIONS

AGENT_INSTRUCTIONS = (
    _CONCEPTS
    + """
COMMON TASKS
- Find data: search_output_ports, then get_output_port_schema for its tables and columns.
- Get access: create_exploration with input_ports, or request_input_ports_for_exploration
  to add output ports to an exploration you already have.
- Answer a question with data: get_current_user, get_explorations with user_id set to
  your user id, get_exploration_input_ports, get_output_port_schema, then query_data.
- Follow up on access: get_user_requests for your requests, and
  list_output_port_role_assignments for the owners who decide on them.

You can request access, but not decide on it: owners approve, deny and revoke access in
the portal. Send owners who ask you to decide on a request there.
"""
)

# REST responses are not shaped for agents: searching returns up to 100 output ports
# with all their metadata. The compact setup searches for the best few by default.
SEARCH_LIMIT = 10
DOCS_COMPACT = DOCS_V3 | {
    "search_output_ports": "Search output ports (published datasets) by meaning. "
    f"Returns the {SEARCH_LIMIT} best matches; raise limit for more. Returns per output "
    "port its id, data_product_id, data_product_name, name, description, access_type "
    "(Unrestricted, Restricted or Private) and domain.",
}
