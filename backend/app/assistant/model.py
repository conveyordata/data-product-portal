import uuid
from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import UUID, DateTime, ForeignKey, Index, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.database.database import Base
from app.shared.model import utcnow


class AssistantConsent(Base):
    __tablename__ = "assistant_consents"

    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    recipient: Mapped[str] = mapped_column(primary_key=True)
    given_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=utcnow()
    )


class AssistantQuestion(Base):
    __tablename__ = "assistant_questions"
    __table_args__ = (
        Index("ix_assistant_questions_user_id_asked_at", "user_id", "asked_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True, default=uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    asked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=utcnow()
    )
    model: Mapped[str]
    outcome: Mapped[Optional[str]]
    steps: Mapped[Optional[int]]
    input_tokens: Mapped[Optional[int]]
    output_tokens: Mapped[Optional[int]]
    duration_ms: Mapped[Optional[int]]
    helpful: Mapped[Optional[bool]]
    reason: Mapped[Optional[str]]
    comment: Mapped[Optional[str]]
    question: Mapped[Optional[str]]
    answer: Mapped[Optional[str]]


class AssistantChat(Base):
    __tablename__ = "assistant_chats"
    __table_args__ = (
        Index("ix_assistant_chats_user_id_updated_at", "user_id", "updated_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE")
    )
    title: Mapped[str]
    messages: Mapped[list[dict]] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=False), server_default=utcnow()
    )


class AssistantSettings(Base):
    __tablename__ = "assistant_settings"

    id: Mapped[int] = mapped_column(primary_key=True, default=1)
    organisation_context: Mapped[str] = mapped_column(Text, default="")
