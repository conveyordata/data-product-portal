from uuid import UUID

from app.shared.schema import ORMModel


class MachineUser(ORMModel):
    id: UUID
    external_id: str
    display_name: str


class ScopedMachineUser(MachineUser):
    data_product_id: UUID
    has_token: bool
