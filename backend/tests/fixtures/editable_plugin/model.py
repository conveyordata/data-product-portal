from typing import Optional

from sqlalchemy import Boolean, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from app.technical_asset_configuration.base_model import BaseTechnicalAssetConfiguration

NAME = "EditableTechnicalAssetConfiguration"


class EditableTechnicalAssetConfiguration(BaseTechnicalAssetConfiguration):
    __tablename__ = "editable_technical_asset_configurations"

    path: Mapped[str] = mapped_column(String, nullable=False)
    zone: Mapped[str] = mapped_column(String, nullable=False, default="landing")
    feature_enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False
    )
    feature_note: Mapped[str] = mapped_column(String, nullable=False, default="")
    max_requests: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    hidden_marker: Mapped[str] = mapped_column(
        String, nullable=False, default="internal"
    )

    __mapper_args__ = {
        "polymorphic_identity": NAME,
    }
