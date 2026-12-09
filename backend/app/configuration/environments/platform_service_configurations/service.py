from typing import Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.configuration.environments.platform_service_configurations.model import (
    EnvironmentPlatformServiceConfiguration as EnvPlatformServiceConfigurationModel,
)
from app.configuration.environments.platform_service_configurations.schema_response import (
    EnvironmentConfigsGet,
    EnvironmentConfigsGetItem,
)


class EnvironmentPlatformServiceConfigurationService:
    def __init__(self, db: Session):
        self.db = db

    def get_environment_platform_service_config(
        self, environment_id: UUID, platform_id: UUID, service_id: UUID
    ) -> EnvironmentConfigsGetItem:
        stmt = select(EnvPlatformServiceConfigurationModel).where(
            EnvPlatformServiceConfigurationModel.environment_id == environment_id,
            EnvPlatformServiceConfigurationModel.platform_id == platform_id,
            EnvPlatformServiceConfigurationModel.service_id == service_id,
        )
        config = self.db.scalar(stmt)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Environment platform service configuration not found",
            )
        return config

    def get_all_platform_service_configs(
        self, platform_id: UUID, service_id: UUID
    ) -> EnvironmentConfigsGet:
        stmt = select(EnvPlatformServiceConfigurationModel).where(
            EnvPlatformServiceConfigurationModel.platform_id == platform_id,
            EnvPlatformServiceConfigurationModel.service_id == service_id,
        )
        return EnvironmentConfigsGet(environment_configs=self.db.scalars(stmt).all())

    def get_environment_platform_service_configs(
        self, environment_id: UUID
    ) -> Sequence[EnvironmentConfigsGetItem]:
        stmt = select(EnvPlatformServiceConfigurationModel).where(
            EnvPlatformServiceConfigurationModel.environment_id == environment_id
        )
        return self.db.scalars(stmt).all()

    def get_environment_platform_service_config_by_id(
        self, config_id: UUID
    ) -> EnvironmentConfigsGetItem:
        config = self.db.get(EnvPlatformServiceConfigurationModel, config_id)
        if not config:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Environment platform service configuration {config_id} not found",
            )
        return config
