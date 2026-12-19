from datetime import datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import column, insert, select, table
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests import engine
from tests.factories import OutputPortFactory, TechnicalAssetFactory, UserFactory
from tests.migration_util import before_migration

REVISION = "5d8b3f1a9c27"  # app/database/alembic/versions/2026_12_14_1000-5d8b3f1a9c27_remove_technical_asset_link_approval.py

pytestmark = pytest.mark.commits

links = table(
    "data_outputs_datasets",
    column("id"),
    column("data_output_id"),
    column("dataset_id"),
    column("status"),
    column("requested_by_id"),
    column("approved_on"),
)
roles = table(
    "roles",
    column("id"),
    column("name"),
    column("scope"),
    column("prototype"),
    column("description"),
    column("permissions"),
)


def test_upgrade__keeps_only_approved_links_once(session: Session):
    user_id = UserFactory().id
    pairs = {}
    for name in ["approved", "mixed", "pending", "denied", "null"]:
        output_port = OutputPortFactory()
        technical_asset = TechnicalAssetFactory(owner=output_port.data_product)
        pairs[name] = (technical_asset.id, output_port.id)
    session.commit()  # allow-commit

    def link(pair, status, approved_on=None):
        return {
            "id": uuid4(),
            "data_output_id": pairs[pair][0],
            "dataset_id": pairs[pair][1],
            "status": status,
            "requested_by_id": user_id,
            "approved_on": approved_on and datetime(2026, 1, approved_on),
        }

    rows = [
        approved := link("approved", "APPROVED", 1),
        link("approved", "APPROVED", 5),
        mixed := link("mixed", "APPROVED", 5),
        link("mixed", "PENDING"),
        link("mixed", "DENIED"),
        link("pending", "PENDING"),
        link("denied", "DENIED"),
        link("null", None),
    ]
    role_id = uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(insert(links), rows)
        connection.execute(
            insert(roles),
            [
                {
                    "id": role_id,
                    "name": "Link approver",
                    "scope": "dataset",
                    "prototype": 0,
                    "description": "Approves Technical Asset links",
                    "permissions": [408, 409, 410],
                }
            ],
        )

    with engine.begin() as connection:
        kept: set[UUID] = set(connection.execute(select(links.c.id)).scalars())
        permissions: list[int] = connection.execute(
            select(roles.c.permissions).where(roles.c.id == role_id)
        ).scalar_one()
    assert kept == {approved["id"], mixed["id"]}
    assert permissions == [408, 410]

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(
            insert(
                table(
                    "data_outputs_datasets",
                    column("id"),
                    column("data_output_id"),
                    column("dataset_id"),
                )
            ),
            [
                {
                    "id": uuid4(),
                    "data_output_id": pairs["approved"][0],
                    "dataset_id": pairs["approved"][1],
                }
            ],
        )
