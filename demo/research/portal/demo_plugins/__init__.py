import os
from typing import ClassVar, Optional
from uuid import UUID

from app.data_products.model import DataProduct
from app.technical_asset_configuration.base_schema import (
    PlatformMetadata,
    TechnicalAssetPlugin,
)
from app.users.schema import User
from sqlalchemy import select
from sqlalchemy.orm import Session


class GCPPlugin(TechnicalAssetPlugin):
    name: ClassVar[str] = "GCPPlugin"

    _platform_metadata = PlatformMetadata(
        display_name="GCP",
        icon_name="gcp-logo.svg",
        icon_package="demo_plugins",
        platform_key="gcp",
        has_environments=False,
        detailed_name="Google Cloud",
    )

    @classmethod
    def get_url(
        cls, id: UUID, db: Session, actor: User, environment: Optional[str] = None
    ) -> str:
        project = os.environ["GCP_PROJECT_ID"]
        url = f"https://console.cloud.google.com/bigquery?project={project}"
        dataset = db.scalar(
            select(DataProduct.namespace).where(
                DataProduct.id == id, DataProduct.technical_assets.any()
            )
        )
        if dataset is None:
            return url
        dataset = dataset.replace("-", "_")
        return f"{url}&ws=!1m5!1m4!3m2!1s{project}!2s{dataset}!23sRESOURCE_LIST"


class RStudioPlugin(TechnicalAssetPlugin):
    name: ClassVar[str] = "RStudioPlugin"

    _platform_metadata = PlatformMetadata(
        display_name="RStudio",
        icon_name="rstudio-logo.svg",
        icon_package="demo_plugins",
        platform_key="rstudio",
        has_environments=False,
        detailed_name="RStudio",
        show_in_form=False,
    )

    @classmethod
    def get_url(
        cls, id: UUID, db: Session, actor: User, environment: Optional[str] = None
    ) -> str:
        return "http://localhost:5074"
