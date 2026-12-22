import numpy as np
import pytest
from sqlalchemy import select

from app.authorization.role_assignments.enums import DecisionStatus
from app.data_products.model import DataProduct, DataProductVisibility
from app.data_products.output_ports.enums import OutputPortAccessFunction
from app.data_products.service import DataProductService
from tests.factories import (
    DataProductFactory,
    OutputPortFactory,
    TechnicalAssetFactory,
    TechnicalAssetOutputPortAssociationFactory,
)
from tests.migration_util import before_migration
from tests.session_util import commit

pytestmark = pytest.mark.commits


def test_upgrade__backfills_existing_data_product_embeddings(session):
    data_product = DataProductFactory(name="Existing product")
    TechnicalAssetFactory(owner=data_product)
    data_product_id = data_product.id
    commit(session)

    with before_migration("8a1d4c7e2f90"):
        pass

    with session.bind.connect() as connection:
        embedding = connection.scalar(
            select(DataProduct.embeddings).where(DataProduct.id == data_product_id)
        )
    assert embedding is not None


def test_upgrade__matches_search_for_ports_and_exposed_assets(session):
    product = DataProductFactory(
        name="Existing product", description="Product description", about="More detail"
    )
    port = OutputPortFactory(data_product=product)
    approved_asset = TechnicalAssetFactory(owner=product)
    pending_asset = TechnicalAssetFactory(owner=product)
    TechnicalAssetOutputPortAssociationFactory(
        output_port=port, technical_asset=approved_asset, status=DecisionStatus.APPROVED
    )
    TechnicalAssetOutputPortAssociationFactory(
        output_port=port, technical_asset=pending_asset, status=DecisionStatus.PENDING
    )
    hidden_product = DataProductFactory(
        name="Hidden product", visibility=DataProductVisibility.HIDDEN
    )
    OutputPortFactory(
        data_product=hidden_product, access_function=OutputPortAccessFunction.PRIVATE
    )
    DataProductService(session).recalculate_search(product.id)
    DataProductService(session).recalculate_search(hidden_product.id)
    product_ids = [product.id, hidden_product.id]
    expected = {
        product_id: session.scalar(
            select(DataProduct.embeddings).where(DataProduct.id == product_id)
        )
        for product_id in product_ids
    }
    assert all(embedding is not None for embedding in expected.values())
    commit(session)

    with before_migration("8a1d4c7e2f90"):
        pass

    with session.bind.connect() as connection:
        for product_id in product_ids:
            embedding = connection.scalar(
                select(DataProduct.embeddings).where(DataProduct.id == product_id)
            )
            assert embedding is not None
            np.testing.assert_allclose(
                embedding, expected[product_id], rtol=1e-5, atol=1e-6
            )
