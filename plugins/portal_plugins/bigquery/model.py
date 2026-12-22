from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.technical_asset_configuration.base_model import BaseTechnicalAssetConfiguration

NAME = "BigQueryTechnicalAssetConfiguration"


class BigQueryTechnicalAssetConfiguration(BaseTechnicalAssetConfiguration):
    __tablename__ = "bigquery_technical_asset_configurations"

    dataset_naming: Mapped[str] = mapped_column(String, nullable=False)
    dataset_id: Mapped[str] = mapped_column(String, nullable=False)

    __mapper_args__ = {
        "polymorphic_identity": NAME,
    }
