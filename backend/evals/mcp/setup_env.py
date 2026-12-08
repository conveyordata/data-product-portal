"""Builds the eval databases.

- DATA_DB: the SwiftGear source data of demo/agents, queried by the data tool.
- TEMPLATE_DB: the portal with backend/sample_data.sql as catalog noise, the
  three SwiftGear data products created through the REST API exactly like
  demo/agents/setup/create_products.py does, and the persona fixtures.
  Every eval run starts from a fresh copy of this database.
"""

import importlib.util
import logging
from functools import partial
from types import ModuleType
from typing import Any

from psycopg import sql

from evals.mcp.data_tool import READ_ONLY_ROLE_PREFIX
from evals.mcp.environment import (
    BACKEND_DIR,
    DATA_DB,
    DEMO_DIR,
    TEMPLATE_DB,
    admin_connection,
    configure,
    recreate_database,
)

logger = logging.getLogger(__name__)

PORTAL_URL = "http://localhost:5050"
JOHN = "john.scientist@pharma.com"
JANE = "jane.researcher@pharma.com"
BOB = "bob.johnson@pharma.com"
CAROL = "carol.analyst@pharma.com"
SYSTEM_ACCOUNT = "systemaccount_bot"

OVERLAY_SQL = """
INSERT INTO data_product_lifecycles (id, name, value, color, is_default)
SELECT gen_random_uuid(), lifecycle.name, lifecycle.value, lifecycle.color, false
FROM (VALUES ('Draft', 0, 'grey'), ('Ready', 1, 'green')) AS lifecycle (name, value, color)
WHERE NOT EXISTS (SELECT 1 FROM data_product_lifecycles WHERE name = lifecycle.name);

INSERT INTO domains (id, name, namespace, description, created_on)
SELECT gen_random_uuid(), domain.name, domain.namespace, domain.description, timezone('utc', now())
FROM (VALUES
    ('Sales', 'sales', 'Responsible for all activities related to sales, customer relationships, and order management.'),
    ('Marketing', 'marketing', 'Focused on customer outreach, promotions, and analyzing customer behavior to drive sales.'),
    ('Logistics', 'logistics', 'Manages inventory, warehousing, and the entire order fulfillment and shipping process.')
) AS domain (name, namespace, description);

INSERT INTO data_product_types (id, name, description, icon_key, created_on)
VALUES (gen_random_uuid(), 'source aligned', 'Data product aligned with a source system', 'INGESTION', timezone('utc', now()));

UPDATE platform_service_configs SET config = '["dpp_demo"]'
WHERE service_id = (SELECT id FROM platform_services WHERE lower(name) = 'postgresql');

INSERT INTO identities (id, type, external_id, created_on)
VALUES ('c4a7e2a9-6f1d-4b8e-9a51-2d3f0c7b8e11', 'user', 'carol.analyst@pharma.com', timezone('utc', now()));
INSERT INTO users (email, id, can_become_admin, first_name, last_name)
VALUES ('carol.analyst@pharma.com', 'c4a7e2a9-6f1d-4b8e-9a51-2d3f0c7b8e11', false, 'Carol', 'Analyst');
"""


def build() -> None:
    configure(TEMPLATE_DB)
    _build_data_db()
    _build_portal_template()


def _build_data_db() -> None:
    recreate_database(DATA_DB)
    with admin_connection() as conn:
        roles = conn.execute(
            "SELECT rolname FROM pg_roles WHERE rolname LIKE %s",
            (f"{READ_ONLY_ROLE_PREFIX}%",),
        ).fetchall()
        for (role,) in roles:
            conn.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(role)))
    with admin_connection(DATA_DB) as conn:
        conn.execute((DEMO_DIR / "data_sources_seed.sql").read_text())
    logger.info("Created %s", DATA_DB)


def _build_portal_template() -> None:
    from app.db_tool import init

    init(force=True, seed_path=str(BACKEND_DIR / "sample_data.sql"))
    with admin_connection(TEMPLATE_DB) as conn:
        conn.execute(OVERLAY_SQL)

    from fastapi.testclient import TestClient

    from app.data_products.output_ports.service import OutputPortService
    from app.database.database import SessionLocal
    from app.main import app

    client = TestClient(app, base_url=PORTAL_URL, headers={"X-User": SYSTEM_ACCOUNT})
    _create_swiftgear_products(client)
    output_ports = _swiftgear_output_ports(client)
    _create_persona_fixtures(client, output_ports)
    with SessionLocal() as db:
        OutputPortService(db).recalculate_search_for_all_output_ports()
        db.commit()
    logger.info("Created %s", TEMPLATE_DB)


def _create_swiftgear_products(client) -> None:
    products: Any = _load_create_products()
    products.requests = client
    products.wait_for_technical_assets = partial(_create_technical_assets, client)
    for product in products.PRODUCTS:
        products.provision_product(product)


def _load_create_products() -> ModuleType:
    spec = importlib.util.spec_from_file_location(
        "create_products", DEMO_DIR / "setup" / "create_products.py"
    )
    if spec is None or spec.loader is None:
        raise RuntimeError("Cannot load demo/agents/setup/create_products.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _create_technical_assets(client, dp_id: str, count: int = 2) -> list[str]:
    """Creates what the demo provisioner would: a PostgreSQL and an OSI asset."""
    dp = _ok(client.get(f"/api/v2/data_products/{dp_id}"))
    namespace = dp["namespace"]
    schema = namespace.replace("-", "_")
    configs = _ok(client.get("/api/v2/configuration/platforms/configs"))
    services = {
        c["service"]["name"].lower(): c
        for c in configs["platform_service_configurations"]
    }
    assets = [
        (
            "postgresql",
            namespace,
            {
                "name": "PostgreSQLTechnicalAssetConfiguration",
                "database": "dpp_demo",
                "schema": schema,
                "access_granularity": "schema",
                "table": "*",
            },
        ),
        (
            "osi",
            f"{namespace}-semantic",
            {
                "name": "OSISemanticModelTechnicalAssetConfiguration",
                "model_name": f"{dp['name']} Semantic Model",
                "location": f"/products/{namespace}/osi.yml",
            },
        ),
    ]
    ids = []
    for service, asset_namespace, configuration in assets:
        config = services[service]
        created = _ok(
            client.post(
                f"/api/v2/data_products/{dp_id}/technical_assets/",
                json={
                    "name": dp["name"],
                    "namespace": asset_namespace,
                    "description": dp["description"],
                    "tag_ids": [],
                    "technical_mapping": "custom",
                    "platform_id": config["platform"]["id"],
                    "service_id": config["service"]["id"],
                    "configuration": configuration,
                },
            )
        )
        _ok(
            client.put(
                f"/api/v2/data_products/{dp_id}/technical_assets/{created['id']}/status",
                json={"status": "active"},
            )
        )
        ids.append(created["id"])
    if len(ids) != count:
        raise RuntimeError(f"Expected {count} technical assets, created {len(ids)}")
    return ids


def _swiftgear_output_ports(client) -> dict[str, dict]:
    result = _ok(client.get("/api/v2/search/output_ports", params={"limit": 1000}))
    wanted = {"inventory-data", "sales-revenue-data", "customer-records"}
    return {
        op["namespace"]: op
        for op in result["output_ports"]
        if op["namespace"] in wanted
    }


def _create_persona_fixtures(client, output_ports: dict[str, dict]) -> None:
    """Bob explores stock risk with approved access to inventory and sales data.
    Carol waits for Jane to approve her request on inventory data."""
    logistics = _domain_id(client, "logistics")
    inventory = output_ports["inventory-data"]
    sales = output_ports["sales-revenue-data"]

    bob_exploration = _create_exploration(
        client,
        BOB,
        "Stock Risk Analysis",
        "stock-risk-analysis",
        "Which top-selling products are at risk of going out of stock.",
        logistics,
        [inventory, sales],
        "Analyse stock-out risk of our best sellers for the Q3 planning.",
    )
    _approve(client, JANE, inventory, bob_exploration)

    _create_exploration(
        client,
        CAROL,
        "Holiday Demand Planning",
        "holiday-demand-planning",
        "Plan inventory for the holiday season.",
        logistics,
        [inventory],
        "Need current stock per SKU to plan holiday replenishment.",
    )


def _create_exploration(
    client,
    user: str,
    name: str,
    namespace: str,
    description: str,
    domain_id: str,
    output_ports: list[dict],
    justification: str,
) -> str:
    created = _ok(
        client.post(
            "/api/v2/explorations",
            headers={"X-User": user},
            json={
                "name": name,
                "namespace": namespace,
                "description": description,
                "domain_id": domain_id,
                "input_ports": {
                    "output_ports": [
                        {"output_port_id": op["id"]} for op in output_ports
                    ],
                    "justification": justification,
                },
            },
        )
    )
    return created["id"]


def _approve(client, user: str, output_port: dict, consumer_id: str) -> None:
    _ok(
        client.post(
            f"/api/v2/data_products/{output_port['data_product_id']}/output_ports/"
            f"{output_port['id']}/input_ports/approve",
            headers={"X-User": user},
            json={"consuming_data_product_id": consumer_id},
        )
    )


def _domain_id(client, namespace: str) -> str:
    domains = _ok(client.get("/api/v2/configuration/domains"))["domains"]
    return next(d["id"] for d in domains if d["namespace"] == namespace)


def _ok(response):
    if response.is_error:
        raise RuntimeError(
            f"{response.request.method} {response.request.url} -> "
            f"{response.status_code}: {response.text}"
        )
    return response.json() if response.content else None
