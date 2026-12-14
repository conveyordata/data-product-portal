from typing import Iterable

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.configuration.technical_asset_sharing.enums import TechnicalAssetSharing
from app.configuration.technical_asset_sharing.model import TechnicalAssetTypeSharing
from app.database.deps import DbSession
from app.plugins.registry import plugin_registry
from app.settings import settings
from app.shared.model import utcnow

DEFAULT_SHARING = TechnicalAssetSharing.DATA_PRODUCTS_AND_EXPLORATIONS
WITHOUT_IDENTITIES = {
    TechnicalAssetSharing.ALL: TechnicalAssetSharing.DATA_PRODUCTS_AND_EXPLORATIONS,
    TechnicalAssetSharing.IDENTITIES: TechnicalAssetSharing.NONE,
}

TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR = HTTPException(
    status_code=status.HTTP_404_NOT_FOUND,
    detail="Technical asset type does not exist or is not enabled",
)
IDENTITY_CONSUMPTION_DISABLED_ERROR = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Identity consumption is not enabled, so a technical asset type can't be shared with identities",
)


class TechnicalAssetSharingService:
    def __init__(self, db: DbSession) -> None:
        self.db = db

    def get_sharing(
        self, technical_asset_types: Iterable[str]
    ) -> dict[str, TechnicalAssetSharing]:
        types = set(technical_asset_types)
        saved = {
            row.technical_asset_type: TechnicalAssetSharing(row.sharing)
            for row in self.db.scalars(
                select(TechnicalAssetTypeSharing).where(
                    TechnicalAssetTypeSharing.technical_asset_type.in_(types)
                )
            )
        }
        return {
            technical_asset_type: _without_identities_while_disabled(
                saved.get(technical_asset_type, DEFAULT_SHARING)
            )
            for technical_asset_type in types
        }

    def update_sharing(
        self, technical_asset_type: str, sharing: TechnicalAssetSharing
    ) -> TechnicalAssetSharing:
        if technical_asset_type not in {
            plugin.name for plugin in plugin_registry.enabled()
        }:
            raise TECHNICAL_ASSET_TYPE_NOT_FOUND_ERROR
        if sharing in WITHOUT_IDENTITIES and not settings.IDENTITY_CONSUMPTION_ENABLED:
            raise IDENTITY_CONSUMPTION_DISABLED_ERROR
        stmt = insert(TechnicalAssetTypeSharing).values(
            technical_asset_type=technical_asset_type, sharing=sharing
        )
        self.db.execute(
            stmt.on_conflict_do_update(
                index_elements=[TechnicalAssetTypeSharing.technical_asset_type],
                set_={"sharing": stmt.excluded.sharing, "updated_on": utcnow()},
            )
        )
        return sharing


def _without_identities_while_disabled(
    sharing: TechnicalAssetSharing,
) -> TechnicalAssetSharing:
    if settings.IDENTITY_CONSUMPTION_ENABLED:
        return sharing
    return WITHOUT_IDENTITIES.get(sharing, sharing)
