from typing import Annotated, ClassVar, Optional, Self

from pydantic import Field, model_validator
from sqlalchemy.orm import Session

from app.technical_asset_configuration.base_schema import (
    Editable,
    FieldDependency,
    PlatformMetadata,
    SelectOption,
    TechnicalAssetPlugin,
    UIElementMetadata,
    UIElementSelect,
)
from app.technical_asset_configuration.enums import UIElementType
from tests.fixtures.editable_plugin.model import NAME
from tests.fixtures.editable_plugin.model import (
    EditableTechnicalAssetConfiguration as EditableTechnicalAssetConfigurationModel,
)


class EditableTechnicalAssetConfiguration(TechnicalAssetPlugin):
    name: ClassVar[str] = NAME

    path: str
    zone: str = "landing"
    feature_enabled: Annotated[bool, Editable] = False
    feature_note: Annotated[str, Editable] = ""
    max_requests: Annotated[Optional[int], Editable] = Field(default=None, ge=1)
    hidden_marker: str = "internal"

    _platform_metadata = PlatformMetadata(
        display_name="Editable",
        icon_name="icon.svg",
        platform_key="editable",
        detailed_name="Path",
    )

    class Meta:
        orm_model = EditableTechnicalAssetConfigurationModel

    @model_validator(mode="after")
    def _normalize_and_validate(self) -> Self:
        if not self.feature_enabled:
            self.feature_note = ""
        if self.feature_note == "forbidden":
            raise ValueError("feature_note cannot be 'forbidden'")
        return self

    @classmethod
    def get_ui_metadata(cls, db: Session) -> list[UIElementMetadata]:
        return [
            UIElementMetadata(
                name="path",
                label="Path",
                type=UIElementType.String,
                required=True,
            ),
            UIElementMetadata(
                name="zone",
                label="Zone",
                type=UIElementType.Select,
                required=True,
                select=UIElementSelect(
                    initial_value="landing",
                    options=[
                        SelectOption(label="Landing", value="landing"),
                        SelectOption(label="Curated", value="curated"),
                    ],
                ),
            ),
            UIElementMetadata(
                name="feature_enabled",
                label="Feature enabled",
                type=UIElementType.Checkbox,
                required=False,
            ),
            UIElementMetadata(
                name="feature_note",
                label="Feature note",
                type=UIElementType.String,
                required=False,
                depends_on=[FieldDependency(field_name="feature_enabled", value=True)],
            ),
            UIElementMetadata(
                name="max_requests",
                label="Max requests",
                type=UIElementType.String,
                required=False,
            ),
            UIElementMetadata(
                name="hidden_marker",
                label="Hidden token",
                type=UIElementType.String,
                required=False,
                hidden=True,
            ),
        ]
