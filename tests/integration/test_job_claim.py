from uuid import uuid4

import pytest

from chatbot_rag.db import SessionFactory
from chatbot_rag.jobs.service import claim_job, fail_job, schedule_job_retry
from chatbot_rag.models import EducationLevel, Job, JobStatus, JobType, User, UserRole


@pytest.mark.asyncio
async def test_terminal_job_is_not_claimed_again(clean_database) -> None:
    async with SessionFactory() as session:
        user = User(
            name="Helena",
            email="helena@example.com",
            password_hash="unused",
            role=UserRole.STUDENT,
            education_level=EducationLevel.HIGH_SCHOOL,
        )
        session.add(user)
        await session.flush()
        job = Job(
            type=JobType.CHAT,
            status=JobStatus.COMPLETED,
            owner_id=user.id,
            resource_id=uuid4(),
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    async with SessionFactory() as session:
        assert await claim_job(session, job_id) is None


@pytest.mark.asyncio
async def test_pending_job_is_claimed_atomically(clean_database) -> None:
    async with SessionFactory() as session:
        user = User(
            name="Helena",
            email="helena@example.com",
            password_hash="unused",
            role=UserRole.STUDENT,
            education_level=EducationLevel.HIGH_SCHOOL,
        )
        session.add(user)
        await session.flush()
        job = Job(
            type=JobType.CHAT,
            status=JobStatus.PENDING,
            owner_id=user.id,
            resource_id=uuid4(),
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    async with SessionFactory() as session:
        claimed = await claim_job(session, job_id)
        assert claimed is not None
        assert claimed.status == JobStatus.PROCESSING
    async with SessionFactory() as session:
        assert await claim_job(session, job_id) is None


@pytest.mark.asyncio
async def test_retryable_failure_returns_job_to_pending(clean_database) -> None:
    async with SessionFactory() as session:
        user = User(name="Helena", email="retry@example.com", password_hash="unused",
                    role=UserRole.STUDENT, education_level=EducationLevel.HIGH_SCHOOL)
        session.add(user)
        await session.flush()
        job = Job(type=JobType.CHAT, status=JobStatus.PENDING, owner_id=user.id,
                  resource_id=uuid4())
        session.add(job)
        await session.commit()
        job_id = job.id

    async with SessionFactory() as session:
        assert await claim_job(session, job_id)
        assert await fail_job(session, job_id, "temporary failure")
        assert await schedule_job_retry(session, job_id, delay_seconds=2)

    async with SessionFactory() as session:
        persisted = await session.get(Job, job_id)
        assert persisted.status == JobStatus.PENDING
        assert persisted.completed_at is None
        assert persisted.next_retry_at is not None
        assert await claim_job(session, job_id)
