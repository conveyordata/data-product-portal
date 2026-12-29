from .config_schema import BaseEnvironmentPlatformServiceConfigurationDetail


class BigQueryConfig(BaseEnvironmentPlatformServiceConfigurationDetail):
    location: str
