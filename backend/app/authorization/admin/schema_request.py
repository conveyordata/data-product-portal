from datetime import datetime

from pydantic import BaseModel


class BecomeAdmin(BaseModel):
    expiry: datetime
