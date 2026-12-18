from datetime import datetime
from typing import Annotated, Any, Literal, Optional, Sequence
from uuid import UUID

from pydantic import Field

from app.assistant.enums import AssistantRole
from app.shared.schema import ORMModel


class AssistantLink(ORMModel):
    title: str
    url: str


class AssistantStep(ORMModel):
    title: str
    detail: str


class AssistantAction(ORMModel):
    kind: Literal[
        "request_access",
        "review_request",
        "create_data_product",
        "edit_data_product",
        "edit_exploration",
        "create_output_port",
        "edit_output_port",
        "create_technical_asset",
        "edit_technical_asset",
        "link_technical_asset",
        "add_team_member",
        "join_team",
        "post_announcement",
    ]
    title: str
    path: str
    prefill: dict[str, Any] = {}
    output_port_id: Optional[UUID] = None
    data_product_id: Optional[UUID] = None
    request_id: Optional[UUID] = None


class AskAssistantResponse(ORMModel):
    id: UUID
    answer: str
    links: list[AssistantLink]
    steps: list[AssistantStep] = []
    actions: list[AssistantAction] = []


class AssistantStatusResponse(ORMModel):
    configured: bool
    recipient: Optional[str]
    consent_given: bool
    models: list[str] = []


class AssistantChatMessage(ORMModel):
    role: AssistantRole
    content: Annotated[str, Field(min_length=1, max_length=20000)]
    question_id: Optional[UUID] = None
    links: list[AssistantLink] = []
    steps: list[AssistantStep] = []
    actions: list[AssistantAction] = []


class AssistantChatSummary(ORMModel):
    id: UUID
    title: str
    updated_at: datetime


class AssistantChatsResponse(ORMModel):
    chats: Sequence[AssistantChatSummary]


class AssistantChat(AssistantChatSummary):
    messages: Sequence[AssistantChatMessage]


class AssistantSettings(ORMModel):
    organisation_context: str
