from string import Formatter

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(extra="ignore")

    BIGQUERY_DATASET_FORMAT: str = "{data_product}__{environment}__{asset}"
    BIGQUERY_DATA_PRODUCT_DATASET_FORMAT: str = ""

    @field_validator("BIGQUERY_DATASET_FORMAT")
    @classmethod
    def validate_dataset_format(cls, value: str) -> str:
        return _with_placeholders(
            value, {"data_product", "asset"}, optional={"environment"}
        )

    @field_validator("BIGQUERY_DATA_PRODUCT_DATASET_FORMAT")
    @classmethod
    def validate_data_product_dataset_format(cls, value: str) -> str:
        if not value:
            return value
        return _with_placeholders(value, {"data_product"}, optional={"environment"})


def _with_placeholders(value: str, required: set[str], optional: set[str]) -> str:
    found = {name for _, name, _, _ in Formatter().parse(value) if name is not None}
    if not required <= found <= required | optional:
        raise ValueError(
            f"must contain {sorted(required)} and may contain {sorted(optional)}"
        )
    return value


settings = Settings()
