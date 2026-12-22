import pytest
from sdk.api_client.models.environment_configs_get_item import (
    EnvironmentConfigsGetItem,
)

ID = "00000000-0000-0000-0000-000000000001"


@pytest.mark.parametrize(
    ("type_name", "settings"),
    [
        ("BigQueryConfig", {"location": "EU"}),
        ("SnowflakeConfig", {"database_name": "sales"}),
        ("AzureBlobConfig", {"storage_account_names": {"default": "account"}}),
        (
            "PostgreSQLConfig",
            {"host": "h", "port": "5432", "admin_user": "u", "admin_pwd": "p"},
        ),
        ("DatabricksConfig", {}),
    ],
)
def test_from_dict__keeps_the_type_and_every_setting(type_name, settings):
    config = {"identifier": "default", **settings}

    item = EnvironmentConfigsGetItem.from_dict(
        {
            "config": [config],
            "id": ID,
            "platform": {"id": ID, "name": "platform"},
            "environment": {
                "id": ID,
                "name": "development",
                "acronym": "dev",
                "context": "",
                "is_default": True,
                "is_global": True,
                "position": 1,
            },
            "service": {
                "id": ID,
                "name": "service",
                "result_string_template": "",
                "technical_info_template": "",
                "platform": {"id": ID, "name": "platform"},
            },
        }
    )

    assert type(item.config[0]).__name__ == type_name
    assert item.config[0].to_dict() == config
