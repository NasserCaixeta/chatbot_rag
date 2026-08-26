from uuid import UUID

from pydantic import BaseModel, Field


class QuestionCreate(BaseModel):
    question: str = Field(min_length=1, max_length=4_000)


class AcceptedJob(BaseModel):
    job_id: UUID
    status: str = "pending"
    resource_id: UUID

