from typing import Optional, Sequence
from uuid import UUID

from app.configuration.technical_asset_sharing.enums import TechnicalAssetSharing
from app.settings import settings
from app.shared.schema import ORMModel
from app.technical_asset_configuration.base_schema import UIElementMetadata


class PlatformTile(ORMModel):
    """Represents a platform tile in the UI"""

    label: str
    value: str  # platform identifier
    icon_name: str
    icon_data_uri: Optional[str] = None
    has_environments: bool = True
    has_config: bool = True
    children: list["PlatformTile"] = []
    show_in_form: bool = True  # Whether to show this platform in the configuration form, can be set to False for platforms that are only meant to be shown as tiles without detailed configuration options


class EnvironmentUIMetadata(ORMModel):
    environment_id: UUID
    ui_metadata: Sequence[UIElementMetadata]


class UIElementMetadataResponse(ORMModel):
    not_configured: bool = False
    ui_metadata: Sequence[UIElementMetadata]
    environment_ui_metadata: Sequence[EnvironmentUIMetadata] = []
    plugin: str
    has_environments: bool
    result_label: str = "Resulting path"
    result_tooltip: str = "The path you can access through this technical asset"
    platform: str
    display_name: str
    icon_name: str
    icon_data_uri: Optional[str] = (
        None  # Set by plugins that ship their own icon. In-tree types leave it unset and the frontend resolves icon_name from its own assets.
    )
    parent_platform: Optional[str] = None
    platform_tile: Optional[PlatformTile] = None
    show_in_form: bool = True
    shareable_with: TechnicalAssetSharing
    namespace_max_length: int = settings.NAMESPACE_MAX_LENGTH
    detailed_name: str


class PluginResponse(ORMModel):
    """Response model for listing available plugins"""

    plugins: Sequence[UIElementMetadataResponse]


class PlatformTileResponse(ORMModel):
    """Response model for platform tiles"""

    platform_tiles: Sequence[PlatformTile]


class URLResponse(ORMModel):
    """Response model for platform URLs"""

    url: str


class RenderTechnicalAssetAccessPathResponse(ORMModel):
    technical_asset_access_path: str
