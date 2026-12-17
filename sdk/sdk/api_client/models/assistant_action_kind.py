from enum import StrEnum


class AssistantActionKind(StrEnum):
    REQUEST_ACCESS = "request_access"
    REVIEW_REQUEST = "review_request"

    def __str__(self) -> str:
        return str(self.value)
