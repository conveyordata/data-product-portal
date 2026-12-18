from collections.abc import Sequence
from uuid import UUID

from app.machine_users.schema import MachineUser, ScopedMachineUser
from app.shared.schema import ORMModel


class MachineUserGet(MachineUser):
    pass


class MachineUsersGetResponse(ORMModel):
    machine_users: Sequence[MachineUserGet]


class MachineUserCreateResponse(ORMModel):
    id: UUID


class MachineUserUpdateResponse(ORMModel):
    id: UUID


class ScopedMachineUsersGetResponse(ORMModel):
    machine_users: Sequence[ScopedMachineUser]


class ScopedMachineUserTokenResponse(ORMModel):
    id: UUID
    token: str
