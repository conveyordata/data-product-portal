from enum import StrEnum


class ElevationStatus(StrEnum):
    NONE = "none"
    PERMANENT = "permanent"
    TEMPORARY = "temporary"

    def __str__(self) -> str:
        return str(self.value)
