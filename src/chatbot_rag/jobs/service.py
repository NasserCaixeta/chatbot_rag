import random
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from chatbot_rag.models import Job, JobStatus, JobType


async def claim_job(session: AsyncSession, job_id: UUID) -> Job | None:
    statement = (
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.PENDING)
        .values(
            status=JobStatus.PROCESSING,
            started_at=datetime.now(UTC),
            next_retry_at=None,
            attempts=Job.attempts + 1,
        )
        .returning(Job)
    )
    job = (await session.execute(statement)).scalar_one_or_none()
    await session.commit()
    return job


async def complete_job(
    session: AsyncSession,
    job_id: UUID,
    result: dict[str, Any] | None = None,
) -> bool:
    statement = (
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.PROCESSING)
        .values(
            status=JobStatus.COMPLETED,
            result=result,
            error=None,
            completed_at=datetime.now(UTC),
        )
    )
    outcome = await session.execute(statement)
    await session.commit()
    return outcome.rowcount == 1


async def fail_job(session: AsyncSession, job_id: UUID, public_error: str) -> bool:
    statement = (
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.PROCESSING)
        .values(
            status=JobStatus.FAILED,
            error=public_error[:2_000],
            completed_at=datetime.now(UTC),
        )
    )
    outcome = await session.execute(statement)
    await session.commit()
    return outcome.rowcount == 1


async def schedule_job_retry(session: AsyncSession, job_id: UUID, *, delay_seconds: float) -> bool:
    statement = (
        update(Job)
        .where(Job.id == job_id, Job.status == JobStatus.FAILED)
        .values(
            status=JobStatus.PENDING,
            error=None,
            completed_at=None,
            next_retry_at=datetime.now(UTC) + timedelta(seconds=delay_seconds),
        )
    )
    outcome = await session.execute(statement)
    await session.commit()
    return outcome.rowcount == 1


def retry_delay_seconds(attempt: int) -> float:
    base = min(300, 2 ** max(attempt, 1))
    return base + random.uniform(0, base * 0.2)


async def pending_jobs_for_reconciliation(
    session: AsyncSession,
    *,
    older_than_seconds: int = 60,
) -> list[Job]:
    cutoff = datetime.now(UTC) - timedelta(seconds=older_than_seconds)
    return list(
        (
            await session.scalars(
                select(Job).where(
                    Job.status == JobStatus.PENDING,
                    Job.created_at < cutoff,
                    or_(Job.next_retry_at.is_(None), Job.next_retry_at <= datetime.now(UTC)),
                )
            )
        ).all()
    )


def task_name_for(job_type: JobType) -> str:
    return {
        JobType.CHAT: "chatbot_rag.rag.tasks.process_chat",
        JobType.INGESTION: "chatbot_rag.documents.tasks.ingest_document",
        JobType.DOCUMENT_REMOVAL: "chatbot_rag.documents.tasks.remove_document",
    }[job_type]
