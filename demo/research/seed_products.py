#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["requests"]
# ///
"""Create the products of products.json in the demo Portal."""

import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import requests

PORTAL = "http://localhost:5071/api/v2"
ADMIN = "Portal.Admin@example.com"


def call(method: str, path: str, body: dict | None = None, user: str = ADMIN) -> dict:
    response = requests.request(
        method, f"{PORTAL}/{path}", json=body, headers={"X-User": user}, timeout=30
    )
    if not response.ok:
        raise SystemExit(f"{method} {path}: {response.status_code} {response.text}")
    return response.json() if response.content else {}


def ids(path: str, key: str = "name") -> dict[str, str]:
    items = next(iter(call("GET", path).values()))
    return {item[key]: item["id"] for item in items}


def data_model(tables: list[dict]) -> dict:
    return {
        "apiVersion": "v3.1.0",
        "kind": "DataContract",
        "schema": [
            {
                "name": table["name"],
                "physicalType": "table",
                "description": table["description"],
                "properties": [
                    {
                        "name": name,
                        "logicalType": type,
                        "description": text,
                        "examples": example or None,
                        "required": True,
                        "primaryKey": name == table.get("key"),
                    }
                    for name, type, text, *example in table["columns"]
                ],
            }
            for table in tables
        ],
    }


def quality_report(spec: dict) -> dict:
    last_night = datetime.now(UTC).replace(hour=2, minute=15, second=0, microsecond=0)
    return {
        "created_at": last_night.isoformat(),
        "overall_status": spec["quality"],
        "description": spec["quality_note"],
        "technical_assets": [
            {
                "name": table["name"].capitalize().replace("_", " "),
                "status": spec["quality"],
            }
            for table in spec["tables"]
        ],
    }


def daily_queries(consumer: str, busy: int) -> dict:
    today = date.today()
    days = [(ago, today - timedelta(days=ago)) for ago in range(1, 366)]
    return {
        "output_port_query_stats_updates": [
            {
                "date": day.isoformat(),
                "consumer_data_product_id": consumer,
                "query_count": busy * (500 - ago) // 500 + day.toordinal() * 7 % 11,
            }
            for ago, day in days
            if day.weekday() < 5
        ]
    }


def main() -> None:
    users = {email.split("@")[0]: id for email, id in ids("users", "email").items()}
    domains = ids("configuration/domains")
    types = ids("configuration/data_product_types")
    tags = ids("configuration/tags", "value")
    access_types = ids("configuration/output_port_access_types", "access_function")
    lifecycle = ids("configuration/data_product_lifecycles")["Ready"]
    gcp = ids("configuration/platforms").get("gcp")
    bigquery = gcp and ids(f"configuration/platforms/{gcp}/services")["bigquery"]
    ports: dict[str, dict] = {}

    for spec in json.loads(Path(__file__).with_name("products.json").read_text()):
        owner = f"{spec['owner']}@example.com"
        owners = [users[spec["owner"]]]
        product = call(
            "POST",
            "data_products",
            {
                "name": spec["name"],
                "namespace": spec["namespace"],
                "description": spec["description"],
                "type_id": types[spec.get("type", "Source-aligned")],
                "domain_id": domains[spec["domain"]],
                "lifecycle_id": lifecycle,
                "owners": owners,
                "tag_ids": [],
            },
            owner,
        )["id"]
        call("PUT", f"data_products/{product}/about", {"about": spec["about"]}, owner)
        print(f"created {spec['name']}")

        if inputs := [ports[name] for name in spec.get("inputs", [])]:
            call(
                "POST",
                f"data_products/{product}/input_ports",
                {
                    "output_ports": [{"output_port_id": port["id"]} for port in inputs],
                    "justification": spec["justification"],
                },
                owner,
            )
            for position, port in enumerate(inputs):
                if port["access"] == "restricted":
                    call(
                        "POST",
                        f"{port['path']}/input_ports/approve",
                        {"consuming_data_product_id": product},
                        port["owner"],
                    )
                busy = 30 - 7 * position
                call(
                    "PATCH", f"{port['path']}/query_stats", daily_queries(product, busy)
                )

        for port_spec in spec.get("ports", []):
            access = port_spec.get("access", "restricted")
            port = call(
                "POST",
                f"data_products/{product}/output_ports",
                {
                    "name": port_spec["name"],
                    "namespace": port_spec["name"].lower().replace(" ", "_"),
                    "description": port_spec["description"],
                    "about": port_spec["about"],
                    "lifecycle_id": lifecycle,
                    "access_type_id": access_types[access],
                    "data_product_access_duration_type": "permanent",
                    "exploration_access_duration_type": "time_bound",
                    "tag_ids": [tags[tag] for tag in port_spec.get("tags", [])],
                    "owners": owners,
                },
                owner,
            )["id"]
            path = f"data_products/{product}/output_ports/{port}"
            ports[port_spec["name"]] = {
                "id": port,
                "path": path,
                "owner": owner,
                "access": access,
            }
            tables = port_spec["tables"]
            call("POST", f"{path}/data_contract", data_model(tables), owner)
            call(
                "POST",
                f"{path}/data_quality_summary",
                quality_report(port_spec),
                owner,
            )
            if queries := port_spec.get("queries"):
                call(
                    "PUT",
                    f"{path}/curated_queries",
                    {"curated_queries": queries},
                    owner,
                )
            if announcement := port_spec.get("announcement"):
                call("POST", f"{path}/announcements", announcement, owner)
            for table in tables if gcp else []:
                asset = call(
                    "POST",
                    f"data_products/{product}/technical_assets",
                    {
                        "name": table["name"].capitalize().replace("_", " "),
                        "namespace": table["name"],
                        "description": table["description"],
                        "platform_id": gcp,
                        "service_id": bigquery,
                        "configuration": {
                            "name": "BigQueryTablePlugin",
                            "table": table["name"],
                        },
                        "tag_ids": [],
                    },
                    owner,
                )["id"]
                call(
                    "POST",
                    f"{path}/technical_assets/add",
                    {"technical_asset_id": asset},
                    owner,
                )


if __name__ == "__main__":
    main()
