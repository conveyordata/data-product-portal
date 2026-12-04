import factory
from faker import Faker

from app.data_products.model import DataProduct, DataProductVisibility
from app.data_products.status import AbstractDataProductStatus
from tests import test_session
from tests.factories.lifecycle import LifecycleFactory
from tests.session_util import casbin_sync_now

from .data_product_type import DataProductTypeFactory
from .domain import DomainFactory
from .model_factory import ModelFactory

fake = Faker()


class DataProductFactory(ModelFactory[DataProduct]):
    class Meta:
        model = DataProduct

    id = factory.Faker("uuid4")
    namespace = factory.Sequence(lambda _: fake.unique.word())
    name = factory.Sequence(lambda _: fake.unique.word())
    description = factory.Faker("text", max_nb_chars=20)
    about = factory.Faker("text", max_nb_chars=20)
    status = AbstractDataProductStatus.PENDING.value
    visibility = DataProductVisibility.DISCOVERABLE

    type = factory.SubFactory(DataProductTypeFactory)
    domain = factory.SubFactory(DomainFactory)
    lifecycle = factory.SubFactory(LifecycleFactory)
    usage = factory.Faker("word")

    @factory.post_generation
    def sync_public_reader_grouping(self, create, extracted, **kwargs):
        if not create:
            return

        casbin_sync_now(test_session).visibility(self)
