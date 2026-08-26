from uuid import uuid4

import pytest
from redis.asyncio import Redis

from chatbot_rag.db import SessionFactory
from chatbot_rag.idempotency.errors import IdempotencyConflict
from chatbot_rag.idempotency.service import IdempotencyService
from chatbot_rag.models import EducationLevel, Job, JobStatus, JobType, User, UserRole


@pytest.mark.asyncio
async def test_replay_returns_original_job_and_changed_payload_conflicts(clean_database) -> None:
    redis = Redis.from_url("redis://localhost:6379/1", decode_responses=True)
    await redis.flushdb()
    async with SessionFactory() as session:
        user = User(
            name="Helena",
            email="helena@example.com",
            password_hash="not-used",
            role=UserRole.STUDENT,
            education_level=EducationLevel.HIGH_SCHOOL,
        )
        session.add(user)
        await session.commit()
        await session.refresh(user)
        user_id = user.id

    resource_id = uuid4()

    async def create_job(session):
        job = Job(
            type=JobType.CHAT,
            status=JobStatus.PENDING,
            owner_id=user_id,
            resource_id=resource_id,
        )
        session.add(job)
        await session.flush()
        return job, {"resource_id": str(resource_id)}

    service = IdempotencyService(redis)
    async with SessionFactory() as session:
        first = await service.execute(
            session,
            user_id=user_id,
            operation="chat.create",
            key="question-1",
            fingerprint="hash-a",
            create=create_job,
        )
    async with SessionFactory() as session:
        replay = await service.execute(
            session,
            user_id=user_id,
            operation="chat.create",
            key="question-1",
            fingerprint="hash-a",
            create=create_job,
        )

    assert replay.replayed is True
    assert replay.job_id == first.job_id

    async with SessionFactory() as session:
        with pytest.raises(IdempotencyConflict):
            await service.execute(
                session,
                user_id=user_id,
                operation="chat.create",
                key="question-1",
                fingerprint="hash-b",
                create=create_job,
            )
    await redis.aclose()
