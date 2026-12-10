import re
from typing import Protocol, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import Column, ColumnElement, exists, select
from sqlalchemy.orm import Session

from app.configuration.data_product_settings.enums import DataProductSettingScope
from app.configuration.data_product_settings.model import DataProductSetting
from app.data_products.technical_assets.model import TechnicalAsset
from app.plugins.registry import TechnicalAssetType, plugin_registry
from app.resource_names.enums import ResourceNameValidityType
from app.resource_names.schema_response import (
    ResourceNameLengthLimits,
    ResourceNameSuggestion,
)
from app.settings import settings
from app.technical_asset_configuration.base_model import TechnicalAssetConfiguration


class NamespacedModel(Protocol):
    namespace: Column[str]


class NamespaceValidator:
    def __init__(
        self,
        model: type[NamespacedModel],
        *,
        conditions: Sequence[ColumnElement[bool]] = (),
        max_length: int | None = None,
    ):
        self.model = model
        self.conditions = conditions
        self.max_length = (
            settings.NAMESPACE_MAX_LENGTH if max_length is None else max_length
        )

    @classmethod
    def for_data_product_setting(
        cls, scope: DataProductSettingScope
    ) -> "NamespaceValidator":
        return cls(DataProductSetting, conditions=[DataProductSetting.scope == scope])

    @classmethod
    def for_technical_asset(
        cls, technical_asset_type: TechnicalAssetType, data_product_id: UUID
    ) -> "NamespaceValidator":
        return cls(
            TechnicalAsset,
            conditions=[
                TechnicalAsset.owner_id == data_product_id,
                TechnicalAsset.configuration_id == TechnicalAssetConfiguration.id,
                TechnicalAssetConfiguration.configuration_type == technical_asset_type,
            ],
            max_length=cls._max_length(technical_asset_type),
        )

    def validate(self, namespace: str, db: Session) -> ResourceNameValidityType:
        if not (len(namespace) <= self.max_length):
            return ResourceNameValidityType.INVALID_LENGTH
        if not re.match(r"\A(?!\.+\Z)[a-z0-9+=,.@_-]+\Z", namespace):
            return ResourceNameValidityType.INVALID_CHARACTERS
        if not self._is_unique(namespace, db):
            return ResourceNameValidityType.DUPLICATE
        return ResourceNameValidityType.VALID

    def ensure_valid(self, namespace: str, db: Session) -> None:
        if (validity := self.validate(namespace, db)) != ResourceNameValidityType.VALID:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid namespace: {validity.value}",
            )

    @classmethod
    def suggestion(
        cls, name: str, technical_asset_type: str | None = None
    ) -> ResourceNameSuggestion:
        max_length = cls._max_length(technical_asset_type)
        namespace = re.sub(
            r"[^a-z0-9+=,.@_-]", "", name.lower().replace(" ", "-")
        ).strip("-")[:max_length]
        return ResourceNameSuggestion(
            resource_name="" if set(namespace) <= {"."} else namespace
        )

    @staticmethod
    def length_limits() -> ResourceNameLengthLimits:
        return ResourceNameLengthLimits(max_length=settings.NAMESPACE_MAX_LENGTH)

    def _is_unique(self, namespace: str, db: Session) -> bool:
        return not db.scalar(
            select(exists().where(self.model.namespace == namespace, *self.conditions))
        )

    @staticmethod
    def _max_length(technical_asset_type: str | None) -> int:
        if technical_asset_type is None:
            return settings.NAMESPACE_MAX_LENGTH
        return (
            plugin_registry.get(technical_asset_type)
            .get_platform_metadata()
            .namespace_max_length
        )
