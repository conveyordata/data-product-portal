from uuid import UUID

from app.shared.schema import ORMModel


class LinkTechnicalAssetsToOutputPortResponse(ORMModel):
    link_id: UUID
