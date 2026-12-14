from datetime import datetime
from uuid import UUID, uuid4

import pytest
from sqlalchemy import column, insert, select, table
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from tests import engine
from tests.factories import OutputPortFactory, TechnicalAssetFactory, UserFactory
from tests.migration_util import before_migration

REVISION = "5d8b3f1a9c27"  # app/database/alembic/versions/2026_12_14_1000-5d8b3f1a9c27_unique_technical_asset_output_port_link.py

pytestmark = pytest.mark.commits

links = table(
    "data_outputs_datasets",
    column("id"),
    column("data_output_id"),
    column("dataset_id"),
    column("status"),
    column("requested_by_id"),
    column("requested_on"),
)


def test_upgrade__keeps_one_link_per_technical_asset_and_output_port(
    session: Session,
):
    user = UserFactory()
    pairs = {}
    for name in [
        "approved",
        "pending",
        "denied",
        "single",
        "null_vs_pending",
        "null_vs_denied",
    ]:
        output_port = OutputPortFactory()
        technical_asset = TechnicalAssetFactory(owner=output_port.data_product)
        pairs[name] = (technical_asset.id, output_port.id)
    session.commit()  # allow-commit

    def link(pair, status, requested_on):
        return {
            "id": uuid4(),
            "data_output_id": pairs[pair][0],
            "dataset_id": pairs[pair][1],
            "status": status,
            "requested_by_id": user.id,
            "requested_on": datetime(2026, 1, requested_on),
        }

    rows = [
        approved := link("approved", "APPROVED", 1),
        link("approved", "PENDING", 3),
        link("approved", "DENIED", 5),
        link("approved", None, 7),
        pending := link("pending", "PENDING", 1),
        link("pending", "DENIED", 5),
        link("denied", "DENIED", 1),
        denied := link("denied", "DENIED", 5),
        single := link("single", "DENIED", 1),
        null_pending := link("null_vs_pending", "PENDING", 1),
        link("null_vs_pending", None, 5),
        null_denied := link("null_vs_denied", "DENIED", 1),
        link("null_vs_denied", None, 5),
    ]
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(insert(links), rows)

    with engine.begin() as connection:
        kept: set[UUID] = set(connection.execute(select(links.c.id)).scalars())
    assert kept == {
        approved["id"],
        pending["id"],
        denied["id"],
        single["id"],
        null_pending["id"],
        null_denied["id"],
    }

    with pytest.raises(IntegrityError), engine.begin() as connection:
        connection.execute(insert(links), [link("single", "PENDING", 2)])
