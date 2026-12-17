from enum import StrEnum
from typing import Annotated, Optional

from pydantic import Field

from app.assistant.enums import AssistantRole
from app.assistant.schema_response import AssistantChatMessage
from app.shared.schema import ORMModel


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


class AssistantRatingReason(StrEnum):
    WRONG = "wrong"
    OFF_TOPIC = "off_topic"
    NO_SOURCE = "no_source"
    UNCLEAR = "unclear"
    OTHER = "other"


class RateAssistantAnswerRequest(ORMModel):
    helpful: bool
    reason: Optional[AssistantRatingReason] = None
    comment: Annotated[Optional[str], Field(max_length=1000)] = None


class SaveAssistantChatRequest(ORMModel):
    messages: Annotated[list[AssistantChatMessage], Field(min_length=1, max_length=200)]


class UpdateAssistantSettingsRequest(ORMModel):
    organisation_context: Annotated[str, Field(max_length=20000)]
