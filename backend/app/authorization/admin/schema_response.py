from enum import StrEnum
from typing import Optional

from pydantic import BaseModel

from app.shared.schema import ApiDateTime


class ElevationStatus(StrEnum):
    NONE = "none"
    TEMPORARY = "temporary"
    PERMANENT = "permanent"


class AdminElevationResponse(BaseModel):
    elevation: ElevationStatus
    expiry: Optional[ApiDateTime] = None
