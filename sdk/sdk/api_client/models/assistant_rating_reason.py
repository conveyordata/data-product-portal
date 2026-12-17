from enum import StrEnum


class AssistantRatingReason(StrEnum):
    NO_SOURCE = "no_source"
    OFF_TOPIC = "off_topic"
    OTHER = "other"
    UNCLEAR = "unclear"
    WRONG = "wrong"

    def __str__(self) -> str:
        return str(self.value)
