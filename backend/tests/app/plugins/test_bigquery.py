import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from portal_plugins.bigquery.model import (
    BigQueryTechnicalAssetConfiguration as BigQueryModel,
)
from portal_plugins.bigquery.schema import BigQueryTechnicalAssetConfiguration
from sqlalchemy import column, func, select, table
from sqlalchemy.orm import Session

from app.data_products.model import DataProductVisibility
from app.data_products.technical_assets.enums import TechnicalMapping
from app.data_products.technical_assets.model import TechnicalAsset
from app.data_products.technical_assets.status import TechnicalAssetStatus
from app.database.visibility import acting_as
from app.technical_asset_configuration.base_schema import PluginContext
from tests import engine
from tests.factories import DataProductFactory, TechnicalAssetFactory, UserFactory

IN_USE = "already used by another Technical Asset"


def _context(data_product) -> PluginContext:
    return PluginContext.build(data_product, "raw", TechnicalMapping.Default)


def test_validate_configuration__counts_assets_of_a_hidden_data_product(session):
    hidden = TechnicalAssetFactory(
        owner=DataProductFactory(visibility=DataProductVisibility.HIDDEN),
        configuration=BigQueryModel(
            dataset_naming="asset", dataset_id="sales__{environment}__raw"
        ),
    )
    context = _context(DataProductFactory(namespace="sales"))

    with acting_as(session, UserFactory().id):
        session.expire_all()
        visible = select(TechnicalAsset.id).where(TechnicalAsset.id == hidden.id)
        assert session.scalar(visible) is None

        with pytest.raises(ValueError, match=IN_USE):
            BigQueryTechnicalAssetConfiguration().validate_configuration(
                context, session
            )


@pytest.mark.commits
def test_validate_configuration__refuses_a_dataset_claimed_while_waiting(session):
    data_product = DataProductFactory(namespace="sales")
    owner_id, context = data_product.id, _context(data_product)

    with (
        ThreadPoolExecutor() as pool,
        Session(engine) as first,
        Session(engine) as second,
    ):
        BigQueryTechnicalAssetConfiguration().validate_configuration(context, first)
        first.add(
            TechnicalAsset(
                name="Raw",
                namespace="raw",
                description="",
                status=TechnicalAssetStatus.ACTIVE,
                technical_mapping=TechnicalMapping.Default,
                owner_id=owner_id,
                configuration=BigQueryModel(
                    dataset_naming="asset", dataset_id="sales__{environment}__raw"
                ),
            )
        )
        first.flush()

        pid = second.scalar(select(func.pg_backend_pid()))
        waiting = pool.submit(
            BigQueryTechnicalAssetConfiguration().validate_configuration,
            context,
            second,
        )
        try:
            _wait_for_lock(first, pid)
        finally:
            first.commit()  # allow-commit

        with pytest.raises(ValueError, match=IN_USE):
            waiting.result(timeout=5)


def _wait_for_lock(session: Session, pid: int) -> None:
    blocked = (
        select(func.count())
        .select_from(table("pg_locks"))
        .where(
            column("pid") == pid,
            column("locktype") == "advisory",
            column("granted").is_(False),
        )
    )
    for _ in range(100):
        if session.scalar(blocked):
            return
        time.sleep(0.05)
    pytest.fail("The second request does not wait for the lock")
