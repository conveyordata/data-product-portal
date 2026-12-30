#!/usr/bin/env -S uv run
# /// script
# requires-python = ">=3.11"
# dependencies = ["google-cloud-bigquery", "requests"]
# ///
"""Make the Portal real in BigQuery: approved requests can read, new tables get created."""

import os
import time

import requests
from google.api_core.exceptions import BadRequest, GoogleAPICallError, NotFound
from google.auth.exceptions import GoogleAuthError
from google.cloud import bigquery

PORTAL = "http://localhost:5071/api/v2"
PROJECT = os.environ["GCP_PROJECT_ID"]
ADMIN = {"X-User": "Portal.Admin@example.com"}
ACCOUNTS = f"@{PROJECT}.iam.gserviceaccount.com"
ROLE = "roles/bigquery.dataViewer"


def fetch(path: str) -> requests.Response:
    response = requests.get(f"{PORTAL}/{path}", headers=ADMIN, timeout=30)
    response.raise_for_status()
    return response


def get(path: str) -> list[dict]:
    return next(iter(fetch(path).json().values()))


def dataset_of(product: dict) -> str:
    return product["namespace"].replace("-", "_")


def approved_readers() -> dict[str, set[str]]:
    readers = {}
    for product in get("data_products"):
        ports = f"data_products/{product['id']}/output_ports"
        for port in get(ports):
            path = f"{ports}/{port['id']}"
            approved = {
                "serviceAccount:"
                + i["consuming_abstract_data_product"]["namespace"].replace("_", "-")
                + ACCOUNTS
                for i in get(f"{path}/input_ports")
                if i["status"] == "approved" and i["consuming_abstract_data_product"]
            }
            for link in fetch(path).json()["technical_asset_links"]:
                table = link["technical_asset"]["configuration"]
                if table["dataset"] == dataset_of(product):
                    name = f"{table['dataset']}.{table['table']}"
                    readers.setdefault(name, set()).update(approved)
    return readers


def set_readers(client: bigquery.Client, name: str, readers: set[str]) -> set[str]:
    table = f"{PROJECT}.{name}"
    policy = client.get_iam_policy(table)
    others = [b for b in policy.bindings if b["role"] != ROLE]
    current = {m for b in policy.bindings if b["role"] == ROLE for m in b["members"]}

    def save(members: set[str]) -> None:
        nonlocal policy
        policy.bindings = [*others]
        if members:
            policy.bindings.append({"role": ROLE, "members": members})
        policy = client.set_iam_policy(table, policy)

    granted = current & readers
    save(granted)
    for reader in sorted(readers - granted):
        try:
            save(granted | {reader})
            granted.add(reader)
        except BadRequest:
            print(f"{name}: {reader} has no Google account", flush=True)
    return granted


def table_owners() -> dict[str, str]:
    return {
        f"{asset['configuration']['dataset']}.{asset['configuration']['table']}": product[
            "namespace"
        ]
        for product in get("data_products")
        for asset in get(f"data_products/{product['id']}/technical_assets")
        if asset["configuration"]["dataset"] == dataset_of(product)
    }


def create_if_missing(client: bigquery.Client, name: str, product: str) -> None:
    table = f"{PROJECT}.{name}"
    try:
        client.get_table(table)
    except NotFound:
        dataset = bigquery.Dataset(table.rpartition(".")[0])
        dataset.location = "EU"
        dataset.access_entries = [
            bigquery.AccessEntry("OWNER", "specialGroup", "projectOwners"),
            bigquery.AccessEntry(
                "WRITER", "userByEmail", product.replace("_", "-") + ACCOUNTS
            ),
        ]
        client.create_dataset(dataset, exists_ok=True)
        client.create_table(table)
        print(f"{name} created for {product}", flush=True)


def revoke_all(client: bigquery.Client, name: str) -> None:
    try:
        set_readers(client, name, set())
    except NotFound:
        pass


def update(client: bigquery.Client, done: dict[str, set[str]]) -> None:
    owners = table_owners()
    approved = approved_readers()
    for name in [*owners, *(done.keys() - owners.keys())]:
        readers = approved.get(name, set())
        try:
            if name not in owners:
                revoke_all(client, name)
                del done[name]
            elif done.get(name) != readers:
                create_if_missing(client, name, owners[name])
                granted = set_readers(client, name, readers)
                done[name] = readers
                names = ", ".join(
                    reader.removeprefix("serviceAccount:").split("@")[0]
                    for reader in sorted(granted)
                )
                print(f"{name} can be read by: {names or 'nobody'}", flush=True)
        except (
            GoogleAPICallError,
            GoogleAuthError,
            requests.RequestException,
            ValueError,
        ) as error:
            print(f"{name}, trying again: {error}", flush=True)


def main() -> None:
    client = bigquery.Client(project=PROJECT)
    done: dict[str, set[str]] = {}
    while True:
        try:
            update(client, done)
        except requests.RequestException as error:
            print(f"trying again: {error}", flush=True)
        time.sleep(2)


if __name__ == "__main__":
    main()
