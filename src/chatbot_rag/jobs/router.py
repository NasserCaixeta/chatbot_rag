from uuid import UUID

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from chatbot_rag.auth.dependencies import CurrentUser, SessionDependency
from chatbot_rag.jobs.schemas import JobRead
from chatbot_rag.models import Job

router = APIRouter(prefix="/jobs", tags=["jobs"])


@router.get("/{job_id}", response_model=JobRead)
async def detail(job_id: UUID, user: CurrentUser, session: SessionDependency) -> JobRead:
    job = await session.scalar(
        select(Job).where(
            Job.id == job_id,
            Job.owner_id == user.id,
        )
    )
    if job is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="job not found")
    return JobRead.model_validate(job)

