import json
from typing import Optional
from urllib.parse import urlencode
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.configuration.environments.model import Environment
from app.configuration.environments.platform_configurations.model import (
    EnvironmentPlatformConfiguration,
)
from app.configuration.platforms.model import Platform
from app.users.model import User as UserModel

CONSOLE_URL = "https://console.cloud.google.com/"


def get_gcp_plugin_url(
    cls: type[object],
    id: UUID,
    db: Session,
    actor: UserModel,
    environment: Optional[str] = None,
) -> str:
    config = db.scalar(
        select(EnvironmentPlatformConfiguration.config)
        .join(EnvironmentPlatformConfiguration.environment)
        .join(EnvironmentPlatformConfiguration.platform)
        .where(Environment.name == environment, func.lower(Platform.name) == "gcp")
    )
    if config is None:
        return CONSOLE_URL
    query = urlencode({"project": json.loads(config)["project_id"]})
    return f"{CONSOLE_URL}home/dashboard?{query}"
