"""The data plane every MCP setup shares: read-only SQL on the SwiftGear data,
limited to the schemas an exploration has approved access to.

Each set of schemas gets its own login role that can only read those schemas,
standing in for the credentials a provisioner would hand out.
"""

import hashlib
import json
from typing import Annotated, Any

import psycopg
from fastmcp import FastMCP
from fastmcp.exceptions import ToolError
from psycopg import sql
from pydantic import Field

from evals.mcp.environment import DATA_DB, admin_connection

MAX_ROWS = 200
READ_ONLY_ROLE_PREFIX = "mcp_eval_ro_"
SETUP_LOCK = 4242

DESCRIPTION = """Run a read-only PostgreSQL query on the data one of your explorations has approved access to.

The query runs with the access of that exploration: only the schemas of the output ports
it has approved access to are readable. Results are limited to 200 rows."""

APPROVED_SCHEMAS = """
    SELECT DISTINCT a.name, pg.schema
    FROM explorations e
    JOIN abstract_data_products a ON a.id = e.id AND a.deleted_at IS NULL
    JOIN users u ON u.id = e.owner_id
    LEFT JOIN input_ports ip
        ON ip.consuming_abstract_data_product_id = e.id
        AND ip.status = 'APPROVED' AND ip.deleted_at IS NULL
    LEFT JOIN data_outputs_datasets link
        ON link.dataset_id = ip.dataset_id
        AND link.status = 'APPROVED' AND link.deleted_at IS NULL
    LEFT JOIN data_outputs ta ON ta.id = link.data_output_id AND ta.deleted_at IS NULL
    LEFT JOIN postgresql_technical_asset_configurations pg ON pg.id = ta.configuration_id
    WHERE u.email = %(email)s
      AND (a.id::text = %(ref)s OR a.namespace = %(ref)s OR lower(a.name) = lower(%(ref)s))
    """


def register_query_data(mcp: FastMCP) -> None:
    @mcp.tool(name="query_data", description=DESCRIPTION)
    def query_data(
        exploration: Annotated[
            str, Field(description="Id or namespace of one of your explorations.")
        ],
        query: Annotated[str, Field(description="The SQL query to run.")],
    ) -> dict[str, Any]:
        schemas = _approved_schemas(exploration)
        result = _run(_ensure_role(schemas), schemas, query)
        return json.loads(json.dumps(result, default=str))


def _approved_schemas(exploration: str) -> list[str]:
    from app.settings import settings

    with admin_connection(settings.POSTGRES_DB) as conn:
        rows = conn.execute(
            APPROVED_SCHEMAS,
            {"email": settings.DEFAULT_USERNAME, "ref": exploration.strip()},
        ).fetchall()
    if not rows:
        raise ToolError(f"You have no exploration '{exploration}'.")
    schemas = sorted({schema for _, schema in rows if schema})
    if not schemas:
        raise ToolError(
            f"Exploration '{rows[0][0]}' has no approved access to PostgreSQL data."
        )
    return schemas


def _ensure_role(schemas: list[str]) -> str:
    role = (
        READ_ONLY_ROLE_PREFIX
        + hashlib.sha256(",".join(schemas).encode()).hexdigest()[:12]
    )
    with admin_connection(DATA_DB) as conn, conn.transaction():
        conn.execute("SELECT pg_advisory_xact_lock(%s)", (SETUP_LOCK,))
        exists = conn.execute(
            "SELECT 1 FROM pg_roles WHERE rolname = %s", (role,)
        ).fetchone()
        if not exists:
            conn.execute(
                sql.SQL("CREATE ROLE {} LOGIN PASSWORD {}").format(
                    sql.Identifier(role), sql.Literal(role)
                )
            )
            conn.execute(
                sql.SQL("ALTER ROLE {} SET default_transaction_read_only = on").format(
                    sql.Identifier(role)
                )
            )
            for schema in schemas:
                conn.execute(
                    sql.SQL("GRANT USAGE ON SCHEMA {} TO {}").format(
                        sql.Identifier(schema), sql.Identifier(role)
                    )
                )
                conn.execute(
                    sql.SQL("GRANT SELECT ON ALL TABLES IN SCHEMA {} TO {}").format(
                        sql.Identifier(schema), sql.Identifier(role)
                    )
                )
    return role


def _run(role: str, schemas: list[str], query: str) -> dict[str, Any]:
    from app.settings import settings

    with psycopg.connect(
        host=settings.POSTGRES_SERVER,
        port=settings.POSTGRES_PORT,
        user=role,
        password=role,
        dbname=DATA_DB,
        options=f"-c statement_timeout=10000 -c search_path={','.join(schemas)}",
    ) as conn:
        try:
            cursor = conn.execute(query)  # type: ignore[arg-type]
        except psycopg.Error as error:
            raise ToolError(str(error).strip()) from error
        if cursor.description is None:
            return {"columns": [], "rows": [], "row_count": 0}
        rows = cursor.fetchmany(MAX_ROWS + 1)
        return {
            "columns": [column.name for column in cursor.description],
            "rows": [list(row) for row in rows[:MAX_ROWS]],
            "row_count": min(len(rows), MAX_ROWS),
            "truncated": len(rows) > MAX_ROWS,
        }
