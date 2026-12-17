import factory

from tests.fixtures.editable_plugin.model import EditableTechnicalAssetConfiguration
from tests.fixtures.fake_plugin.model import FakeTechnicalAssetConfiguration
from tests.fixtures.sizing_plugin.model import (
    SizingConfiguration,
    SizingTechnicalAssetConfiguration,
)


class EditableTechnicalAssetConfigurationFactory(
    factory.alchemy.SQLAlchemyModelFactory
):
    class Meta:
        model = EditableTechnicalAssetConfiguration

    id = factory.Faker("uuid4")
    path = "path"
    zone = "landing"
    feature_enabled = False
    feature_note = ""
    max_requests = None
    hidden_marker = "internal"


class TechnicalAssetConfigurationFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = FakeTechnicalAssetConfiguration

    id = factory.Faker("uuid4")
    path = "path"
    granular = False
    table = ""


class SizingTechnicalAssetConfigurationFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = SizingTechnicalAssetConfiguration

    id = factory.Faker("uuid4")
    path = "path"


class SizingConfigurationFactory(factory.alchemy.SQLAlchemyModelFactory):
    class Meta:
        model = SizingConfiguration
