from typing import Optional
from uuid import UUID

from pydantic import EmailStr

from app.shared.schema import ApiDateTime, ORMModel


class User(ORMModel):
    id: UUID
    email: EmailStr
    external_id: str
    first_name: str
    last_name: str
    has_seen_tour: bool
    deactivated_at: Optional[ApiDateTime] = None
