from pydantic import BaseModel

from app.resource_names.enums import ResourceNameValidityType


class ResourceNameValidation(BaseModel):
    validity: ResourceNameValidityType


class ResourceNameSuggestion(BaseModel):
    resource_name: str


class ResourceNameLengthLimits(BaseModel):
    max_length: int
