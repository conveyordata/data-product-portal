import factory

from app.data_products.technical_assets.model import TechnicalAsset
from app.data_products.technical_assets.status import TechnicalAssetStatus
from tests import test_session
from tests.factories import (
    DataProductFactory,
    PlatformServiceFactory,
    TagFactory,
)
from tests.factories.model_factory import ModelFactory
from tests.factories.technical_asset_configuration import (
    TechnicalAssetConfigurationFactory,
)


class TechnicalAssetFactory(ModelFactory[TechnicalAsset]):
    class Meta:
        model = TechnicalAsset

    id = factory.Faker("uuid4")
    name = factory.Faker("word")
    namespace = factory.Sequence(lambda n: f"technical-asset-{n}")
    description = factory.Faker("text", max_nb_chars=20)
    status = TechnicalAssetStatus.ACTIVE.value

    service = factory.SubFactory(PlatformServiceFactory)

    @factory.post_generation
    def platform_id(self, create, extracted, **kwargs):
        self.platform_id = self.service.platform_id

    owner = factory.SubFactory(DataProductFactory)

    technical_mapping = "default"
    configuration = factory.SubFactory(TechnicalAssetConfigurationFactory)

    @factory.post_generation
    def tags(self, create, extracted, **kwargs):
        if not create:
            # If we are just doing DataOutputFactory.build(), don't save tags
            return

        if extracted:
            # If called as: DataOutputFactory(tags=[tag1, tag2])
            for tag in extracted:
                self.tags.append(tag)
        else:
            # If called without arguments, create a default tag
            self.tags.append(TagFactory())
        # This is broken somehow without an explicit commit
        test_session.commit()  # allow-commit
