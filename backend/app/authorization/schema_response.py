from datetime import datetime
from enum import StrEnum
from typing import Optional

from pydantic import BaseModel


class AccessResponse(BaseModel):
    allowed: bool


class ElevationStatus(StrEnum):
    NONE = "none"
    TEMPORARY = "temporary"
    PERMANENT = "permanent"


class AdminElevationResponse(BaseModel):
    elevation: ElevationStatus
    expiry: Optional[datetime] = None
