import uuid
from datetime import datetime
from typing import Optional
from uuid import uuid4

from sqlalchemy import UUID, DateTime, ForeignKey, Index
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
