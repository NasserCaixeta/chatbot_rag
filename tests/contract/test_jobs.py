from uuid import uuid4

import pytest

from chatbot_rag.auth.security import decode_token
from chatbot_rag.db import SessionFactory
from chatbot_rag.models import Job, JobStatus, JobType


@pytest.mark.asyncio
async def test_job_is_visible_only_to_owner(client, student_headers, second_student_headers) -> None:
    token = student_headers["Authorization"].removeprefix("Bearer ")
    owner_id = decode_token(token, expected_type="access").sub
    async with SessionFactory() as session:
        job = Job(
            type=JobType.CHAT,
            status=JobStatus.PENDING,
            owner_id=owner_id,
            resource_id=uuid4(),
        )
        session.add(job)
        await session.commit()
        job_id = job.id

    owner_response = await client.get(f"/api/v1/jobs/{job_id}", headers=student_headers)
    stranger_response = await client.get(f"/api/v1/jobs/{job_id}", headers=second_student_headers)

    assert owner_response.status_code == 200
    assert owner_response.json()["status"] == "pending"
    assert stranger_response.status_code == 404
