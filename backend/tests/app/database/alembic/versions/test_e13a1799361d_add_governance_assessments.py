import pytest
from sqlalchemy import inspect

from tests import engine
from tests.migration_util import before_migration

pytestmark = pytest.mark.commits


def test_upgrade__creates_governance_tables():
    tables = {
        "governance_runs",
        "governance_evaluations",
        "governance_check_results",
        "governance_port_observations",
        "governance_resource_references",
    }
    with before_migration("e13a1799361d"):
        assert not tables.intersection(inspect(engine).get_table_names())
    assert tables.issubset(inspect(engine).get_table_names())
