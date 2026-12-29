import json

from sqlalchemy import event, select

from app.configuration.environments.platform_service_configurations.model import (
    EnvironmentPlatformServiceConfiguration,
)
from tests import engine
from tests.factories import (
    EnvironmentFactory,
    EnvPlatformConfigFactory,
    EnvPlatformServiceConfigFactory,
    PlatformServiceFactory,
)


def test_platform_config__comes_from_the_same_environment_without_a_query_per_row(
    session,
):
    service = PlatformServiceFactory()
    for project in ("dev", "prd", None):
        environment = EnvironmentFactory(name=f"environment-{project}")
        EnvPlatformServiceConfigFactory(
            environment=environment, platform=service.platform, service=service
        )
        if project:
            EnvPlatformConfigFactory(
                environment=environment,
                platform=service.platform,
                config=json.dumps({"project_id": project}),
            )
    session.expire_all()
    queries: list[str] = []

    def record(_, __, statement, *___):
        queries.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        configs = session.scalars(select(EnvironmentPlatformServiceConfiguration)).all()
        projects = {json.loads(c.platform_config).get("project_id") for c in configs}
    finally:
        event.remove(engine, "before_cursor_execute", record)

    assert projects == {"dev", "prd", None}
    assert len([q for q in queries if q.startswith("SELECT")]) == 2


def test_platform_config__duplicate_platform_settings_do_not_duplicate_the_row(session):
    config = EnvPlatformServiceConfigFactory(platform=PlatformServiceFactory().platform)
    for _ in range(2):
        EnvPlatformConfigFactory(
            environment=config.environment,
            platform=config.platform,
            config='{"project_id": "dev"}',
        )
    session.expire_all()

    configs = session.scalars(select(EnvironmentPlatformServiceConfiguration)).all()

    assert [c.platform_config for c in configs] == ['{"project_id": "dev"}']
