from pydantic import BaseModel

from app.shared.schema import ApiDateTime


class BecomeAdmin(BaseModel):
    expiry: ApiDateTime
