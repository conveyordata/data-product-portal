from typing import Any, Literal, Optional

from fastapi.encoders import jsonable_encoder
from pydantic import BaseModel, ConfigDict, Field, field_validator


# Took relevant properties from: https://github.com/bitol-io/open-data-contract-standard/blob/main/docs/schema.md
class SchemaPropertyRequest(BaseModel):
    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    name: str
    business_name: Optional[str] = Field(None, alias="businessName")
    logical_type: Optional[str] = Field(None, alias="logicalType")
    physical_type: Optional[str] = Field(None, alias="physicalType")
    description: Optional[str] = None
    tags: list[str] = []
    examples: Optional[list[Any]] = None
    primary_key: bool = Field(False, alias="primaryKey")
    primary_key_position: Optional[int] = Field(None, alias="primaryKeyPosition")
    unique: bool = False
    required: bool = False
    partitioned: bool = False
    partition_key_position: Optional[int] = Field(None, alias="partitionKeyPosition")
    properties: list["SchemaPropertyRequest"] = []

    @field_validator("examples")
    @classmethod
    def ensure_examples_are_json_serializable(
        cls, value: Optional[list[Any]]
    ) -> Optional[list[Any]]:
        if value is None:
            return None
        return jsonable_encoder(value)


SchemaPropertyRequest.model_rebuild()


class SchemaObjectRequest(BaseModel):
    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    name: str
    logical_type: Optional[str] = Field(None, alias="logicalType")
    physical_type: Optional[str] = Field(None, alias="physicalType")
    physical_name: Optional[str] = Field(None, alias="physicalName")
    description: Optional[str] = None
    properties: list[SchemaPropertyRequest] = []


class BitolContractRequest(BaseModel):
    """
    Accepts a BitOL data contract (https://bitol-io.github.io/open-data-contract-standard/).
    Only v3 contracts are accepted. Only the `schema` section is extracted; all other fields are ignored.
    """

    model_config = ConfigDict(validate_by_name=True, validate_by_alias=True)

    api_version: str = Field(alias="apiVersion", pattern=r"^v3\.")
    kind: Literal["DataContract"]
    schema_objects: list[SchemaObjectRequest] = Field(default=[], alias="schema")
