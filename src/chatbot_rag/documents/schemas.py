from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict

from chatbot_rag.models import DocumentStatus


class DocumentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    original_name: str
    media_type: str
    size_bytes: int
    status: DocumentStatus
    page_count: int
    chunk_count: int
    error: str | None
    created_at: datetime


class DocumentPage(BaseModel):
    items: list[DocumentRead]


class AcceptedDocumentJob(BaseModel):
    job_id: UUID
    status: str = "pending"
    resource_id: UUID

