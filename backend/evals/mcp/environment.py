import json
import os
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

import psycopg
from psycopg import sql

BACKEND_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = BACKEND_DIR.parent
DEMO_DIR = REPO_DIR / "demo" / "agents"
RESULTS_DIR = Path(__file__).resolve().parent / "results"

TEMPLATE_DB = "mcp_eval_template"
DATA_DB = "mcp_eval_dpp_demo"
PLUGINS = [
    "PostgreSQLTechnicalAssetConfiguration",
    "OSISemanticModelTechnicalAssetConfiguration",
]


def configure(portal_db: str, user: str | None = None) -> None:
    """Point the backend settings at an eval database. Call before importing app."""
    os.chdir(BACKEND_DIR)
    if user:
        os.environ["DEFAULT_USERNAME"] = user
    os.environ.update(
        {
            "POSTGRES_DB": portal_db,
            "ENABLED_PLUGINS": json.dumps(PLUGINS),
            "OIDC_ENABLED": "false",
            "POSTHOG_ENABLED": "false",
            "OPENTELEMETRY_TRACES_ENABLED": "false",
            "AUTHORIZER_AUTOLOAD_ENABLED": "false",
            "SLOW_QUERY_LOGGING_ENABLED": "false",
            "LOG_LEVEL": "WARNING",
            "WEBHOOK_V2_URL": "",
        }
    )


@contextmanager
def admin_connection(dbname: str = "postgres") -> Iterator[psycopg.Connection]:
    from app.settings import settings

    with psycopg.connect(
        host=settings.POSTGRES_SERVER,
        port=settings.POSTGRES_PORT,
        user=settings.POSTGRES_USER,
        password=settings.POSTGRES_PASSWORD,
        dbname=dbname,
        autocommit=True,
    ) as conn:
        yield conn


def recreate_database(name: str, template: str | None = None) -> None:
    with admin_connection() as conn:
        conn.execute(
            sql.SQL("DROP DATABASE IF EXISTS {} WITH (FORCE)").format(
                sql.Identifier(name)
            )
        )
        statement = sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name))
        if template:
            statement += sql.SQL(" TEMPLATE {}").format(sql.Identifier(template))
        conn.execute(statement)
