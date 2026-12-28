import factory

from app.configuration.theme_settings.model import SETTINGS_ID, ThemeSettings
from tests.factories.model_factory import ModelFactory


class ThemeSettingsFactory(ModelFactory[ThemeSettings]):
    class Meta:
        model = ThemeSettings

    id = SETTINGS_ID
    portal_name = factory.Faker("word")
