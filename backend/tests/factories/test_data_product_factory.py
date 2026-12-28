from app.authorization.casbin.rules import ResourceRole
from app.authorization.casbin.sources import DATA_PRODUCT_READER_ROLE
from app.data_products.model import DataProductVisibility
from tests.factories import DataProductFactory
from tests.session_util import holds


def test_syncs_public_reader_grouping_for_discoverable_data_products():
    data_product = DataProductFactory(visibility=DataProductVisibility.DISCOVERABLE)
    assert holds(ResourceRole("*", DATA_PRODUCT_READER_ROLE, str(data_product.id)))


def test_does_not_assign_public_reader_grouping_for_hidden_data_products():
    data_product = DataProductFactory(visibility=DataProductVisibility.HIDDEN)
    assert not holds(ResourceRole("*", DATA_PRODUCT_READER_ROLE, str(data_product.id)))
