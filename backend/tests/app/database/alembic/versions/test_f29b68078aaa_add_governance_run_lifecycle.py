from uuid import uuid4

import pytest
from sqlalchemy import column, insert, select, table

from tests import engine
from tests.migration_util import before_migration

pytestmark = pytest.mark.commits
REVISION = "f29b68078aaa"
runs = table("governance_runs", column("id"), column("status"), column("scheduled_for"))


def test_upgrade__preserves_existing_runs():
    run_id = uuid4()
    with before_migration(REVISION), engine.begin() as connection:
        connection.execute(insert(runs).values(id=run_id))

    with engine.begin() as connection:
        row = connection.execute(
            select(runs.c.status, runs.c.scheduled_for).where(runs.c.id == run_id)
        ).one()
    assert row == ("completed", None)

    with before_migration(REVISION), engine.begin() as connection:
        assert connection.scalar(select(runs.c.id).where(runs.c.id == run_id)) == run_id
