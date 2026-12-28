from enum import StrEnum


class CheckReason(StrEnum):
    INAPPLICABLE = "inapplicable"

    def __str__(self) -> str:
        return str(self.value)
