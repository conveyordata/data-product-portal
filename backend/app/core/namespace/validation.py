from typing import Optional
from uuid import UUID

from sqlalchemy import and_, exists, select
from sqlalchemy.orm import Session

from app.data_products.technical_assets.model import TechnicalAsset
from app.plugins.registry import TechnicalAssetType, plugin_registry
from app.resource_names.service import ResourceNameService
from app.technical_asset_configuration.base_model import TechnicalAssetConfiguration


class TechnicalAssetNamespaceValidator(ResourceNameService):
    def __init__(self, technical_asset_type: TechnicalAssetType):
        super().__init__(model=TechnicalAsset)
        self.technical_asset_type = technical_asset_type
        self.max_length = (
            plugin_registry.get(technical_asset_type)
            .get_platform_metadata()
            .namespace_max_length
        )

    def _is_unique(
        self,
        namespace: str,
        db: Session,
        data_product_id: Optional[UUID] = None,
    ) -> bool:
        if data_product_id is None:
            raise ValueError(
                "TechnicalAssetNamespaceValidator requires a Data Product ID "
                "to check uniqueness with the Data Product as scope"
            )

        return not db.scalar(
            select(
                exists().where(
                    and_(
                        TechnicalAsset.namespace == namespace,
                        TechnicalAsset.owner_id == data_product_id,
                        TechnicalAsset.configuration_id
                        == TechnicalAssetConfiguration.id,
                        TechnicalAssetConfiguration.configuration_type
                        == self.technical_asset_type,
                    )
                )
            )
        )
