from enum import StrEnum


class AssistantOutcome(StrEnum):
    ANSWERED = "answered"
    DECLINED = "declined"
    NO_ANSWER = "no_answer"
    TIMED_OUT = "timed_out"
    FAILED = "failed"


class AssistantRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"
