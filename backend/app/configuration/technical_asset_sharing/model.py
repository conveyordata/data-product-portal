from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base
from app.shared.model import BaseORM


class TechnicalAssetTypeSharing(Base, BaseORM):
    __tablename__ = "technical_asset_type_sharing"

    technical_asset_type: Mapped[str] = mapped_column(String, primary_key=True)
    shareable_with: Mapped[str] = mapped_column(String, nullable=False)
