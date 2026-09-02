from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from chatbot_rag.models import JobStatus, MessageRole


class ConversationRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    created_at: datetime
    updated_at: datetime


class ConversationPage(BaseModel):
    items: list[ConversationRead]
    next_cursor: datetime | None


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    role: MessageRole
    content: str
    language: str
    status: JobStatus
    provider: str | None
    model: str | None
    rag_route: str | None
    generation_duration_ms: int | None
    sources: list[dict]
    created_at: datetime
    completed_at: datetime | None


class MessagePage(BaseModel):
    items: list[MessageRead]
    next_cursor: datetime | None
