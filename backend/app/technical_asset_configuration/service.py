from inspect import getattr_static
from typing import TYPE_CHECKING, Optional, Sequence
from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select

from app.configuration.allowed_consumers.enums import AllowedConsumers
from app.configuration.allowed_consumers.service import (
    AllowedConsumersService,
)
from app.configuration.environments.model import (
    ENVIRONMENT_DISPLAY_ORDER,
)
from app.configuration.environments.model import Environment as EnvironmentModel
from app.configuration.platforms.platform_services.model import PlatformService
from app.data_products.model import ensure_data_product_exists
from app.database.deps import DbSession
from app.technical_asset_configuration.schema_request import (
    RenderTechnicalAssetAccessPathRequest,
)

if TYPE_CHECKING:
    from app.users.schema import User

from app.plugins.registry import plugin_registry
from app.technical_asset_configuration.base_schema import (
    PluginContext,
    TechnicalAssetPlugin,
)
from app.technical_asset_configuration.schema_response import (
    EnvironmentUIMetadata,
    PlatformTile,
    UIElementMetadataResponse,
)


class PluginService:
    def __init__(self, db: DbSession):
        self.db = db

    def get_all_technical_assets_ui_metadata(
        self,
    ) -> Sequence[UIElementMetadataResponse]:
        """Generate UI metadata for every enabled plugin"""
        plugins = plugin_registry.enabled()
        allowed_consumers = AllowedConsumersService(self.db).get_allowed_consumers(
            plugin.name for plugin in plugins
        )
        return [
            metadata_response
            for plugin in plugins
            if (
                metadata_response := self._build_metadata_response(
                    plugin, allowed_consumers[plugin.name]
                )
            )
            is not None
        ]

    def get_technical_asset_ui_metadata_by_name(
        self, plugin_name: str
    ) -> UIElementMetadataResponse:
        all_plugins = self.get_all_technical_assets_ui_metadata()

        # Find the plugin by name
        plugin = next((p for p in all_plugins if p.plugin == plugin_name), None)
        if plugin is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Plugin '{plugin_name}' not found",
            )

        return plugin

    def _build_metadata_response(
        self,
        plugin_class: type[TechnicalAssetPlugin],
        allowed_consumers: AllowedConsumers,
    ) -> Optional[UIElementMetadataResponse]:
        """Build a complete metadata response for a plugin"""
        try:
            platform_meta = plugin_class.get_platform_metadata()
            return UIElementMetadataResponse(
                ui_metadata=plugin_class.get_ui_metadata(self.db),
                environment_ui_metadata=self._environment_ui_metadata(plugin_class),
                plugin=plugin_class.name,
                icon_data_uri=plugin_class.get_icon_data_uri(),
                platform=platform_meta.platform_key,
                display_name=platform_meta.display_name,
                icon_name=platform_meta.icon_name,
                parent_platform=platform_meta.parent_platform,
                result_label=platform_meta.result_label,
                has_environments=platform_meta.has_environments,
                result_tooltip=platform_meta.result_tooltip,
                detailed_name=platform_meta.detailed_name,
                show_in_form=platform_meta.show_in_form,
                allowed_consumers=allowed_consumers,
                namespace_max_length=platform_meta.namespace_max_length,
            )
        except NotImplementedError:
            return UIElementMetadataResponse(
                not_configured=True,
                ui_metadata=[],
                plugin=plugin_class.name,
                icon_data_uri=plugin_class.get_icon_data_uri(),
                platform=platform_meta.platform_key,
                display_name=platform_meta.display_name,
                icon_name=platform_meta.icon_name,
                parent_platform=platform_meta.parent_platform,
                show_in_form=platform_meta.show_in_form,
                allowed_consumers=allowed_consumers,
                namespace_max_length=platform_meta.namespace_max_length,
                result_label=platform_meta.result_label,
                result_tooltip=platform_meta.result_tooltip,
                detailed_name=platform_meta.detailed_name,
                has_environments=platform_meta.has_environments,
            )

    def _environment_ui_metadata(
        self, plugin_class: type[TechnicalAssetPlugin]
    ) -> list[EnvironmentUIMetadata]:
        settings = plugin_class.environment_configuration
        if settings is None:
            return []
        return [
            EnvironmentUIMetadata(
                environment_id=environment.id,
                ui_metadata=settings.ui_metadata(environment),
            )
            for environment in self.db.scalars(
                select(EnvironmentModel).order_by(*ENVIRONMENT_DISPLAY_ORDER)
            )
        ]

    def get_platform_tiles(self) -> Sequence[PlatformTile]:
        """Build the complete platform tile structure for the UI"""
        all_metadata = self.get_all_technical_assets_ui_metadata()
        # Filter to only configured platforms
        return self._build_tile_hierarchy(all_metadata)

    def get_url(
        self,
        plugin_name: str,
        id: UUID,
        actor: "User",
        environment: Optional[str] = None,
    ) -> str:
        enabled_plugins = plugin_registry.enabled()
        plugin_class = next(
            (
                cls
                for cls in enabled_plugins
                if cls.get_platform_metadata().platform_key == plugin_name
            ),
            None,
        )
        if not plugin_class:
            plugin_class = self._parent_platform_url_plugin(
                plugin_name, enabled_plugins
            )
        if not plugin_class:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"Plugin '{plugin_name}' not found",
            )
        try:
            return plugin_class.get_url(id, self.db, actor, environment)
        except NotImplementedError as err:
            raise HTTPException(
                status_code=status.HTTP_501_NOT_IMPLEMENTED,
                detail=f"Plugin '{plugin_name}' does not implement URL retrieval",
            ) from err

    @staticmethod
    def _parent_platform_url_plugin(
        parent_platform: str, plugins: Sequence[type[TechnicalAssetPlugin]]
    ) -> Optional[type[TechnicalAssetPlugin]]:
        children = [
            plugin
            for plugin in plugins
            if plugin.get_platform_metadata().parent_platform == parent_platform
        ]
        not_implemented = getattr_static(TechnicalAssetPlugin, "get_url").__func__
        implementing = [
            child
            for child in children
            if getattr_static(child, "get_url").__func__ is not not_implemented
        ]
        if len({getattr_static(c, "get_url").__func__ for c in implementing}) > 1:
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail=(
                    f"Plugins under platform '{parent_platform}' "
                    f"({', '.join(sorted(c.name for c in implementing))}) "
                    "implement get_url differently. Children of one platform "
                    "share its tile, so they must share the same get_url."
                ),
            )
        return next(iter(implementing), next(iter(children), None))

    def _build_tile_hierarchy(
        self, metadata_list: Sequence[UIElementMetadataResponse]
    ) -> list[PlatformTile]:
        """Organize tiles into parent-child hierarchy"""
        parent_tiles: dict[str, PlatformTile] = {}
        child_tiles: dict[str, list[PlatformTile]] = {}

        for meta in metadata_list:
            tile = PlatformTile(
                label=meta.display_name,
                value=meta.platform,
                icon_name=meta.icon_name,
                icon_data_uri=meta.icon_data_uri,
                has_environments=meta.has_environments,
                has_config=True,
                show_in_form=meta.show_in_form,
                children=[],
            )

            if meta.parent_platform:
                # Add as child
                child_tiles.setdefault(meta.parent_platform, []).append(tile)

                # Ensure parent exists
                if meta.parent_platform not in parent_tiles:
                    parent_tiles[meta.parent_platform] = PlatformTile(
                        label=meta.parent_platform.upper(),
                        value=meta.parent_platform,
                        icon_name=f"{meta.parent_platform}-logo.svg",
                        has_environments=True,
                        has_config=True,
                        show_in_form=meta.show_in_form,
                        children=[],
                    )
            else:
                # Add as top-level tile
                parent_tiles.setdefault(meta.platform, tile)

        # Attach children to parents
        for parent_key, children in child_tiles.items():
            if parent_key in parent_tiles:
                parent_tiles[parent_key].children = children

        return list(parent_tiles.values())

    def render_technical_asset_access_path(
        self, request: RenderTechnicalAssetAccessPathRequest
    ) -> str:
        template = self.db.scalar(
            select(PlatformService.result_string_template).where(
                PlatformService.id == request.service_id,
                PlatformService.platform_id == request.platform_id,
            )
        )

        if not template:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Template not found for the given platform and service",
            )

        return request.configuration.render_template(
            template,
            plugin_context=PluginContext.build(
                ensure_data_product_exists(request.data_product_id, self.db),
                request.namespace,
                request.technical_mapping,
            ),
        )
