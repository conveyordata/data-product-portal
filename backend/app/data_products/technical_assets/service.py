import copy
from datetime import datetime, timezone
from typing import Any, Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from pydantic import ValidationError
from sqlalchemy import any_, exists, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.authorization.role_assignments.enums import DecisionStatus
from app.configuration.access_modes.model import AccessMode as AccessModeModel
from app.configuration.tags.model import Tag as TagModel
from app.configuration.tags.model import ensure_tag_exists
from app.core.context import queue_event
from app.data_products.model import DataProduct as DataProductModel
from app.data_products.model import ensure_data_product_exists
from app.data_products.output_port_technical_assets_link.model import (
    TechnicalAssetOutputPortAssociation,
)
from app.data_products.output_port_technical_assets_link.model import (
    TechnicalAssetOutputPortAssociation as TechnicalAssetOutputPortAssociationModel,
)
from app.data_products.output_ports.model import OutputPort as OutputPortModel
from app.data_products.output_ports.model import ensure_output_port_exists
from app.data_products.service import DataProductService
from app.data_products.technical_assets.enums import TechnicalMapping
from app.data_products.technical_assets.environment_configuration_service import (
    TechnicalAssetEnvironmentConfigurationService,
)
from app.data_products.technical_assets.model import (
    TechnicalAsset as TechnicalAssetModel,
)
from app.data_products.technical_assets.schema_request import (
    CreateTechnicalAssetRequest,
    NewTechnicalAssetConfigurationValidation,
    TechnicalAssetConfigurationUpdate,
    TechnicalAssetStatusUpdate,
    TechnicalAssetUpdate,
)
from app.data_products.technical_assets.schema_response import (
    UpdateTechnicalAssetResponse,
)
from app.data_products.technical_assets.status import TechnicalAssetStatus
from app.graph.graph import Graph
from app.plugins.registry import plugin_registry
from app.resource_names.validator import NamespaceValidator
from app.technical_asset_configuration.base_schema import (
    ConfigurationFieldError,
    PluginContext,
    TechnicalAssetPlugin,
)
from app.users.model import User as UserModel

TECHNICAL_ASSET_ACCESS_MODES_INCOMPATIBLE_ERROR = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="Access modes of technical asset are incompatible with access modes of output port",
)

TECHNICAL_ASSET_ALREADY_LINKED_ERROR = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Technical Asset already exists in output port",
)

TECHNICAL_ASSET_NOT_ACTIVE_ERROR = HTTPException(
    status_code=status.HTTP_400_BAD_REQUEST,
    detail="Cannot link technical asset that is not active",
)

TECHNICAL_ASSET_NOT_SHAREABLE_ERROR = HTTPException(
    status_code=status.HTTP_409_CONFLICT,
    detail="Technical assets of this type are not shareable and cannot be linked to an Output Port",
)


def ensure_technical_asset_shareable(technical_asset: TechnicalAssetModel) -> None:
    plugin = plugin_registry.get(technical_asset.configuration.configuration_type)
    if not plugin.get_platform_metadata().shareable:
        raise TECHNICAL_ASSET_NOT_SHAREABLE_ERROR


class TechnicalAssetService:
    def __init__(self, db: Session):
        self.db = db

    def _get_tags(self, tag_ids: list[UUID]) -> list[TagModel]:
        tags = []
        for tag_id in tag_ids:
            tag = ensure_tag_exists(tag_id, self.db)
            tags.append(tag)
        return tags

    def _get_access_modes(
        self, access_mode_ids: list[UUID], technical_asset_type
    ) -> list[AccessModeModel]:
        if not access_mode_ids:
            if self.db.scalar(
                select(
                    exists().where(
                        technical_asset_type
                        == any_(AccessModeModel.technical_asset_types)
                    )
                )
            ):
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Technical asset type {technical_asset_type} requires at least one access mode",
                )
            return []
        access_modes = self.db.scalars(
            select(AccessModeModel).where(AccessModeModel.id.in_(access_mode_ids))
        ).all()
        if len(access_mode_ids) != len(access_modes):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid access modes provided",
            )
        for access_mode in access_modes:
            if technical_asset_type not in access_mode.technical_asset_types:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Access mode {access_mode.name} is not compatible with technical asset type {technical_asset_type}",
                )
        return access_modes

    @staticmethod
    def get_status_for(technical_mapping: TechnicalMapping):
        if technical_mapping == TechnicalMapping.Default:
            return TechnicalAssetStatus.ACTIVE
        return TechnicalAssetStatus.PENDING

    def _filter_environment_configurations_by_data_product(
        self, technical_assets: Sequence[TechnicalAssetModel]
    ) -> None:
        for technical_asset in technical_assets:
            allowed_environment_ids = {
                declaration.environment_id
                for declaration in technical_asset.owner.environments
            }
            technical_asset.environment_configurations = [
                config
                for config in technical_asset.environment_configurations
                if config.environment_id in allowed_environment_ids
            ]

    def get_technical_assets(self) -> Sequence[TechnicalAssetModel]:
        technical_assets = (
            self.db.scalars(
                select(TechnicalAssetModel).options(
                    selectinload(TechnicalAssetModel.environment_configurations),
                    joinedload(TechnicalAssetModel.owner).selectinload(
                        DataProductModel.environments
                    ),
                    selectinload(TechnicalAssetModel.output_port_links)
                    .selectinload(TechnicalAssetOutputPortAssociationModel.output_port)
                    .raiseload("*"),
                )
            )
            .unique()
            .all()
        )
        self._filter_environment_configurations_by_data_product(technical_assets)
        return technical_assets

    def get_technical_asset(
        self, data_product_id: UUID, id: UUID
    ) -> TechnicalAssetModel:
        technical_asset = self.db.scalar(
            (
                select(TechnicalAssetModel)
                .where(TechnicalAssetModel.id == id)
                .where(TechnicalAssetModel.owner_id == data_product_id)
            ).options(
                selectinload(TechnicalAssetModel.output_port_links),
                selectinload(TechnicalAssetModel.environment_configurations),
                joinedload(TechnicalAssetModel.owner).selectinload(
                    DataProductModel.environments
                ),
            )
        )
        if not technical_asset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Technical asset not found",
            )
        self._filter_environment_configurations_by_data_product([technical_asset])
        return technical_asset

    def get_technical_asset_by_id(self, id: UUID) -> TechnicalAssetModel:
        owner_id = self.db.scalar(
            select(TechnicalAssetModel.owner_id).where(TechnicalAssetModel.id == id)
        )
        return self.get_technical_asset(owner_id, id)

    def create_technical_asset(
        self, data_product_id: UUID, technical_asset: CreateTechnicalAssetRequest
    ) -> TechnicalAssetModel:
        self.db.execute(
            select(DataProductModel.id)
            .where(DataProductModel.id == data_product_id)
            .with_for_update()
        )
        NamespaceValidator.for_technical_asset(
            technical_asset.configuration.name, data_product_id
        ).ensure_valid(technical_asset.namespace, self.db)

        context = self._new_asset_context(
            data_product_id,
            technical_asset.namespace,
            technical_asset.technical_mapping or TechnicalMapping.Default,
        )
        if technical_asset.technical_mapping == TechnicalMapping.Default:
            technical_asset.configuration.validate_configuration(context, self.db)

        environment_service = TechnicalAssetEnvironmentConfigurationService(self.db)
        environment_values = environment_service.prepare_create(
            technical_asset.configuration, context, technical_asset.environment_values
        )

        technical_asset_schema = technical_asset.parse_pydantic_schema()
        technical_asset_schema.pop("environment_values")
        tags = self._get_tags(technical_asset_schema.pop("tag_ids", []))
        access_modes = self._get_access_modes(
            technical_asset_schema.pop("access_mode_ids", []),
            technical_asset.configuration.name,
        )
        technical_asset_schema.pop("sourceAligned")  # Remove deprecated field

        technical_asset_status = self.get_status_for(technical_asset.technical_mapping)  # type: ignore[arg-type]
        model = TechnicalAssetModel(
            **technical_asset_schema,
            tags=tags,
            access_modes=access_modes,
            owner_id=data_product_id,
            status=technical_asset_status,
        )
        self.db.add(model)
        self.db.flush()
        environment_service.create(
            model.configuration_id,
            type(technical_asset.configuration),
            environment_values,
        )
        DataProductService(self.db).recalculate_search(data_product_id)
        return model

    def get_technical_asset_with_environment_values(
        self, data_product_id: UUID, id: UUID
    ) -> TechnicalAssetModel:
        technical_asset = self.get_technical_asset(data_product_id, id)
        technical_asset.environment_values = (  # type: ignore[attr-defined]
            TechnicalAssetEnvironmentConfigurationService(self.db).get_values(
                technical_asset
            )
        )
        return technical_asset

    def update_technical_asset_configuration(
        self,
        data_product_id: UUID,
        id: UUID,
        update: TechnicalAssetConfigurationUpdate,
    ) -> UpdateTechnicalAssetResponse:
        self.db.execute(
            select(TechnicalAssetModel.id)
            .where(
                TechnicalAssetModel.id == id,
                TechnicalAssetModel.owner_id == data_product_id,
            )
            .with_for_update()
        )
        technical_asset = self.get_technical_asset(data_product_id, id)
        validated_configuration = self._prepare_shared_configuration_update(
            technical_asset, update
        )
        if update.environment_values is not None:
            TechnicalAssetEnvironmentConfigurationService(self.db).replace(
                technical_asset,
                update.environment_values,
                proposed_configuration=validated_configuration,
            )
        if validated_configuration is not None:
            validated_values = validated_configuration.model_dump()
            for field_name in type(validated_configuration).editable_fields():
                setattr(
                    technical_asset.configuration,
                    field_name,
                    validated_values[field_name],
                )
            self.db.flush()
            DataProductService(self.db).recalculate_search(data_product_id)
        queue_event(technical_asset.to_event())
        return UpdateTechnicalAssetResponse(id=technical_asset.id)

    def validate_new_technical_asset_configuration(
        self,
        data_product_id: UUID,
        validation: NewTechnicalAssetConfigurationValidation,
    ) -> None:
        context = self._new_asset_context(
            data_product_id, validation.namespace, validation.technical_mapping
        )
        if validation.technical_mapping == TechnicalMapping.Default:
            validation.configuration.validate_configuration(context, self.db)
        TechnicalAssetEnvironmentConfigurationService(self.db).prepare_create(
            validation.configuration,
            context,
            validation.environment_values,
        )

    def validate_technical_asset_configuration(
        self,
        data_product_id: UUID,
        id: UUID,
        update: TechnicalAssetConfigurationUpdate,
    ) -> None:
        technical_asset = self.get_technical_asset(data_product_id, id)
        validated_configuration = self._prepare_shared_configuration_update(
            technical_asset, update
        )
        if update.environment_values is not None:
            TechnicalAssetEnvironmentConfigurationService(self.db).validate(
                technical_asset,
                update.environment_values,
                proposed_configuration=validated_configuration,
            )

    def _prepare_shared_configuration_update(
        self,
        technical_asset: TechnicalAssetModel,
        update: TechnicalAssetConfigurationUpdate,
    ) -> Optional[TechnicalAssetPlugin]:
        environment_values_omitted = update.environment_values is None
        if update.configuration is None and environment_values_omitted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="At least one of 'configuration' or 'environment_values' must be provided",
            )
        if update.configuration == {} and environment_values_omitted:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Configuration update cannot be empty",
            )
        if update.configuration is None:
            return None
        proposed_configuration = self._validate_shared_configuration_update(
            technical_asset, update.configuration
        )
        supports_environment_settings = (
            type(proposed_configuration).environment_configuration is not None
        )
        if environment_values_omitted and supports_environment_settings:
            self._validate_stored_environment_values(
                technical_asset, proposed_configuration
            )
        return proposed_configuration

    def _validate_stored_environment_values(
        self,
        technical_asset: TechnicalAssetModel,
        proposed_configuration: TechnicalAssetPlugin,
    ) -> None:
        environment_service = TechnicalAssetEnvironmentConfigurationService(self.db)
        stored_values = environment_service.get_values(technical_asset)
        environment_service.validate(
            technical_asset,
            stored_values,
            proposed_configuration=proposed_configuration,
        )

    def _validate_shared_configuration_update(
        self,
        technical_asset: TechnicalAssetModel,
        submitted: dict[str, Any],
    ) -> TechnicalAssetPlugin:
        plugin = plugin_registry.get(technical_asset.configuration.configuration_type)
        editable_fields = plugin.editable_fields()
        if not editable_fields:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="This technical asset has no editable configuration fields",
            )

        current_model = plugin.model_validate(technical_asset.configuration)
        current_values = current_model.model_dump()
        current_json = current_model.model_dump(mode="json")

        errors: list[ConfigurationFieldError] = []
        if "name" in submitted and submitted["name"] != plugin.name:
            errors.append(
                ConfigurationFieldError(
                    field="name",
                    message=f"Plugin configuration type cannot be changed from '{plugin.name}'",
                )
            )

        for key, value in submitted.items():
            if key == "name":
                continue
            if key not in plugin.model_fields:
                errors.append(
                    ConfigurationFieldError(
                        field=key, message="Unknown configuration field"
                    )
                )
            elif key not in editable_fields and not (
                self._same_config_value(value, current_json[key])
                or self._same_config_value(value, current_values[key])
            ):
                errors.append(
                    ConfigurationFieldError(field=key, message="Field is not editable")
                )

        if errors:
            raise self._configuration_http_error(errors)

        merged = {
            **current_values,
            **{
                key: value for key, value in submitted.items() if key in editable_fields
            },
        }
        try:
            return plugin.model_validate(merged)
        except ValidationError as error:
            raise self._configuration_http_error(
                [
                    ConfigurationFieldError(
                        field=str(item["loc"][0]) if item["loc"] else None,
                        message=str(item.get("ctx", {}).get("error", item["msg"])),
                    )
                    for item in error.errors()
                ]
            ) from error

    @staticmethod
    def _same_config_value(left: Any, right: Any) -> bool:
        return (type(left) is bool) == (type(right) is bool) and left == right

    @staticmethod
    def _configuration_http_error(
        errors: list[ConfigurationFieldError],
    ) -> HTTPException:
        return HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=[error.model_dump(mode="json") for error in errors],
        )

    def _new_asset_context(
        self,
        data_product_id: UUID,
        namespace: str,
        technical_mapping: TechnicalMapping,
    ) -> PluginContext:
        return PluginContext.build(
            ensure_data_product_exists(data_product_id, self.db),
            namespace,
            technical_mapping,
        )

    def remove_technical_asset(
        self, data_product_id: UUID, id: UUID
    ) -> TechnicalAssetModel:
        technical_asset = self.get_technical_asset_with_links(data_product_id, id)

        result = copy.deepcopy(technical_asset)
        self.db.delete(technical_asset)
        self.db.flush()
        DataProductService(self.db).recalculate_search(data_product_id)
        return result

    def get_technical_asset_with_links(
        self, data_product_id: UUID, id: UUID
    ) -> TechnicalAssetModel:
        technical_asset: TechnicalAssetModel | None = self.get_technical_asset(
            data_product_id, id
        )
        if not technical_asset:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Required technical asset with {id} does not exist",
            )
        return technical_asset

    def update_technical_asset_status(
        self,
        data_product_id: UUID,
        id: UUID,
        technical_asset_update: TechnicalAssetStatusUpdate,
        *,
        actor: UserModel,
    ) -> None:
        current_technical_asset = self.get_technical_asset_with_links(
            data_product_id, id
        )
        current_technical_asset.status = technical_asset_update.status
        self.db.flush()

    def link_output_port_to_technical_asset(
        self,
        data_product_id: UUID,
        id: UUID,
        output_port_id: UUID,
        *,
        actor: UserModel,
    ) -> TechnicalAssetOutputPortAssociationModel:
        output_port = ensure_output_port_exists(
            output_port_id,
            self.db,
            data_product_id=data_product_id,
            options=[
                selectinload(OutputPortModel.data_product_links),
            ],
        )
        technical_asset = self.get_technical_asset(data_product_id, id)
        if technical_asset.status != TechnicalAssetStatus.ACTIVE:
            raise TECHNICAL_ASSET_NOT_ACTIVE_ERROR
        ensure_technical_asset_shareable(technical_asset)

        if output_port.id in [
            link.output_port_id
            for link in technical_asset.output_port_links
            if link.status != DecisionStatus.DENIED
        ]:
            raise TECHNICAL_ASSET_ALREADY_LINKED_ERROR
        if (
            technical_asset.access_modes
            and output_port.access_modes
            and set(output_port.access_modes) != set(technical_asset.access_modes)
        ):
            raise TECHNICAL_ASSET_ACCESS_MODES_INCOMPATIBLE_ERROR

        # Data output requests always need to be approved
        output_port_link = TechnicalAssetOutputPortAssociationModel(
            output_port_id=output_port_id,
            status=DecisionStatus.PENDING,
            requested_by=actor,
            requested_on=datetime.now(tz=timezone.utc),
        )
        technical_asset.output_port_links.append(output_port_link)
        self.db.flush()
        return output_port_link

    def unlink_output_port_from_technical_asset(
        self, data_product_id: UUID, id: UUID, output_port_id: UUID
    ) -> TechnicalAssetModel:
        ensure_output_port_exists(output_port_id, self.db)
        technical_asset = self.get_technical_asset(data_product_id, id)

        link = next(
            (
                dataset
                for dataset in technical_asset.output_port_links
                if dataset.output_port_id == output_port_id
            ),
            None,
        )
        if not link:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Data product output port for technical asset {id} not found",
            )

        technical_asset.output_port_links.remove(link)
        self.db.flush()
        DataProductService(self.db).recalculate_search(data_product_id)
        return technical_asset

    def update_technical_asset(
        self, data_product_id: UUID, id: UUID, technical_asset: TechnicalAssetUpdate
    ) -> UpdateTechnicalAssetResponse:
        current_technical_asset = self.get_technical_asset(data_product_id, id)
        update_technical_asset = technical_asset.model_dump(exclude_unset=True)

        for k, v in update_technical_asset.items():
            if k == "tag_ids":
                new_tags = self._get_tags(v)
                current_technical_asset.tags = new_tags
            else:
                setattr(current_technical_asset, k, v) if v else None

        self.db.flush()
        DataProductService(self.db).recalculate_search(data_product_id)
        return UpdateTechnicalAssetResponse(id=current_technical_asset.id)

    def get_graph_data(self, data_product_id: UUID, id: UUID, level: int) -> Graph:
        self.get_technical_asset(data_product_id, id)
        graph = DataProductService(self.db).get_graph_data(data_product_id, level)

        for node in graph.nodes:
            if node.isMain:
                node.isMain = False
            if node.id == id:
                node.isMain = True

        return graph

    def get_technical_assets_for_data_product(
        self, data_product_id: UUID
    ) -> Sequence[TechnicalAssetModel]:
        technical_assets = (
            self.db.scalars(
                select(TechnicalAssetModel)
                .options(
                    selectinload(TechnicalAssetModel.environment_configurations),
                    joinedload(TechnicalAssetModel.owner).selectinload(
                        DataProductModel.environments
                    ),
                    selectinload(TechnicalAssetModel.output_port_links)
                    .selectinload(TechnicalAssetOutputPortAssociation.output_port)
                    .selectinload(OutputPortModel.tags)
                    .raiseload("*"),
                )
                .filter(TechnicalAssetModel.owner_id == data_product_id)
            )
            .unique()
            .all()
        )
        self._filter_environment_configurations_by_data_product(technical_assets)
        return technical_assets
