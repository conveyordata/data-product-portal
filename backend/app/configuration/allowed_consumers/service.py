from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.model import TechnicalAssetTypeAllowedConsumers
from app.database.deps import DbSession
from app.plugins.registry import plugin_registry
from app.shared.model import utcnow

DEFAULT_ALLOWED_CONSUMERS = AllowedConsumers.ALL

TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Technical asset type does not exist or is not enabled",
)


class AllowedConsumersService:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get_allowed_consumers(
        self, technical_asset_types: Iterable[str]
    ) -> dict[str, AllowedConsumers]:
        types = set(technical_asset_types)
        saved = {
            row.technical_asset_type: AllowedConsumers(row.allowed_consumers)
            for row in self.db.scalars(
                select(TechnicalAssetTypeAllowedConsumers).where(
                    TechnicalAssetTypeAllowedConsumers.technical_asset_type.in_(types)
                )
            )
        }
        return {
            technical_asset_type: saved.get(
                technical_asset_type, DEFAULT_ALLOWED_CONSUMERS
            )
            for technical_asset_type in types
        }

    def update_allowed_consumers(
        self, technical_asset_type: str, allowed_consumers: AllowedConsumers
    ) -> AllowedConsumers:
        if technical_asset_type not in {
            plugin.name for plugin in plugin_registry.enabled()
        }:
            raise TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR
        stmt = insert(TechnicalAssetTypeAllowedConsumers).values(
            technical_asset_type=technical_asset_type,
            allowed_consumers=allowed_consumers,
        )
        self.db.execute(
            stmt.on_conflict_do_update(
                index_elements=[
                    TechnicalAssetTypeAllowedConsumers.technical_asset_type
                ],
                set_={
                    "allowed_consumers": stmt.excluded.allowed_consumers,
                    "updated_on": utcnow(),
                },
            )
        )
        return allowed_consumers
