from uuid import uuid4

import pytest

from app.core.gcp.get_url import get_gcp_plugin_url
from tests.factories import (
    EnvironmentFactory,
    EnvPlatformConfigFactory,
    PlatformFactory,
)

HOME = "https://console.cloud.google.com/"


@pytest.mark.parametrize(
    ("environment", "expected"),
    [
        ("development", f"{HOME}home/dashboard?project=my-project"),
        ("production", HOME),
        (None, HOME),
    ],
)
def test_get_gcp_plugin_url__opens_the_project_of_the_environment(
    session, environment, expected
):
    EnvPlatformConfigFactory(
        environment=EnvironmentFactory(name="development"),
        platform=PlatformFactory(name="gcp"),
        config='{"project_id": "my-project"}',
    )

    assert get_gcp_plugin_url(object, uuid4(), session, None, environment) == expected
