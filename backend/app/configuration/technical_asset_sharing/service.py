from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.configuration.technical_asset_sharing.enums import TechnicalAssetSharing
from app.configuration.technical_asset_sharing.model import TechnicalAssetTypeSharing
from app.database.deps import DbSession
from app.plugins.registry import plugin_registry
from app.shared.model import utcnow

DEFAULT_SHARING = TechnicalAssetSharing.ALL

TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Technical asset type does not exist or is not enabled",
)


class TechnicalAssetSharingService:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get_sharing(
        self, technical_asset_types: Iterable[str]
    ) -> dict[str, TechnicalAssetSharing]:
        types = set(technical_asset_types)
        saved = {
            row.technical_asset_type: TechnicalAssetSharing(row.shareable_with)
            for row in self.db.scalars(
                select(TechnicalAssetTypeSharing).where(
                    TechnicalAssetTypeSharing.technical_asset_type.in_(types)
                )
            )
        }
        return {
            technical_asset_type: saved.get(technical_asset_type, DEFAULT_SHARING)
            for technical_asset_type in types
        }

    def update_sharing(
        self, technical_asset_type: str, sharing: TechnicalAssetSharing
    ) -> TechnicalAssetSharing:
        if technical_asset_type not in {
            plugin.name for plugin in plugin_registry.enabled()
        }:
            raise TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR
        stmt = insert(TechnicalAssetTypeSharing).values(
            technical_asset_type=technical_asset_type, shareable_with=sharing
        )
        self.db.execute(
            stmt.on_conflict_do_update(
                index_elements=[TechnicalAssetTypeSharing.technical_asset_type],
                set_={
                    "shareable_with": stmt.excluded.shareable_with,
                    "updated_on": utcnow(),
                },
            )
        )
        return sharing
