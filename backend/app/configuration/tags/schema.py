from uuid import UUID

from pydantic import ConfigDict

from app.shared.schema import ORMModel


class Tag(ORMModel):
    model_config = ConfigDict(frozen=True)

    id: UUID
    value: str
