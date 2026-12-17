from enum import StrEnum
from typing import Annotated, Optional

from pydantic import Field

from app.shared.schema import ORMModel


class AssistantRole(StrEnum):
    USER = "user"
    ASSISTANT = "assistant"


class AssistantMessage(ORMModel):
    role: AssistantRole
    content: Annotated[str, Field(min_length=1, max_length=4000)]


class AskAssistantRequest(ORMModel):
    messages: Annotated[list[AssistantMessage], Field(min_length=1, max_length=20)]
    page: Annotated[Optional[str], Field(max_length=500)] = None
    model: Optional[str] = None
    session_id: Annotated[Optional[str], Field(max_length=100)] = None


class GiveAssistantConsentRequest(ORMModel):
    recipient: str


class RateAssistantAnswerRequest(ORMModel):
    helpful: bool
