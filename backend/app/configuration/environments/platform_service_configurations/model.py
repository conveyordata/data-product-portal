import uuid

from sqlalchemy import UUID, Column, ForeignKey, String, and_
from sqlalchemy.orm import Mapped, foreign, mapped_column, relationship

from app.configuration.environments.model import Environment
from app.configuration.environments.platform_configurations.model import (
    EnvironmentPlatformConfiguration,
)
from app.configuration.platforms.model import Platform
from app.configuration.platforms.platform_services.model import PlatformService
from app.database.database import Base
from app.shared.model import BaseORM


class EnvironmentPlatformServiceConfiguration(Base, BaseORM):
    __tablename__ = "env_platform_service_configs"

    id = Column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    environment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("environments.id"))
    platform_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("platforms.id"))
    service_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("platform_services.id"))
    config = Column(String)

    platform: Mapped[Platform] = relationship()
    service: Mapped[PlatformService] = relationship()
    environment: Mapped[Environment] = relationship()
    platform_configuration: Mapped[EnvironmentPlatformConfiguration | None] = (
        relationship(
            primaryjoin=and_(
                environment_id
                == foreign(EnvironmentPlatformConfiguration.environment_id),
                platform_id == foreign(EnvironmentPlatformConfiguration.platform_id),
            ),
            lazy="selectin",
            uselist=False,
            viewonly=True,
        )
    )

    @property
    def platform_config(self) -> str:
        if self.platform_configuration is None:
            return "{}"
        return str(self.platform_configuration.config)
