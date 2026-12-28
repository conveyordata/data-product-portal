from uuid import UUID

from pydantic import AliasChoices, Field

from app.shared.schema import ORMModel


class TechnicalAssetOutputPortAssociation(ORMModel):
    id: UUID
    output_port_id: UUID = Field(
        validation_alias=AliasChoices("output_port_id", "dataset_id")
    )
    technical_asset_id: UUID = Field(
        validation_alias=AliasChoices("technical_asset_id", "data_output_id")
    )
