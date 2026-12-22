import pytest
from sqlalchemy import column, select, table

from tests import engine
from tests.migration_util import before_migration

REVISION = "a8c3d9690e41"  # app/database/alembic/versions/2026_12_14_1200-a8c3d9690e41_add_technical_asset_type_allowed_consumers.py

pytestmark = pytest.mark.commits


def test_upgrade__parameter_store_allows_no_consumers():
    with before_migration(REVISION):
        pass

    allowed_consumers = table(
        "technical_asset_type_allowed_consumers",
        column("technical_asset_type"),
        column("allowed_consumers"),
    )
    with engine.begin() as connection:
        rows = dict(connection.execute(select(allowed_consumers)).all())

    assert rows == {"ParameterStoreTechnicalAssetConfiguration": "none"}
