from typing import Literal, Optional
from uuid import UUID

from app.shared.schema import ORMModel


class AssistantLink(ORMModel):
    title: str
    url: str


class AssistantStep(ORMModel):
    title: str
    detail: str


class AssistantAccessMode(ORMModel):
    id: UUID
    name: str


class AssistantAction(ORMModel):
    kind: Literal["request_access", "review_request"]
    title: str
    output_port_id: Optional[UUID] = None
    data_product_id: Optional[UUID] = None
    request_id: Optional[UUID] = None
    access_modes: list[AssistantAccessMode] = []
    linked_consumer_ids: list[UUID] = []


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
