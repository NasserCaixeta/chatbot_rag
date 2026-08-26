from pathlib import Path

import pytest

from chatbot_rag.config import get_settings
from chatbot_rag.db import SessionFactory
from chatbot_rag.documents.tasks import run_removal
from chatbot_rag.models import (Document, DocumentStatus, EducationLevel, Job, JobStatus,
                                JobType, User, UserRole)


class RecordingStore:
    def __init__(self) -> None:
        self.deleted = []

    async def delete_document(self, document_id):
        self.deleted.append(document_id)


@pytest.mark.asyncio
async def test_removal_deletes_vectors_and_file(clean_database) -> None:
    upload_dir = Path(get_settings().upload_dir)
    upload_dir.mkdir(parents=True, exist_ok=True)
    source = upload_dir / "remove-me.md"
    source.write_text("Atenas", encoding="utf-8")
    async with SessionFactory() as session:
        user = User(name="Admin", email="admin@remove.test", password_hash="x", role=UserRole.ADMIN,
                    education_level=EducationLevel.UNIVERSITY)
        session.add(user)
        await session.flush()
        document = Document(original_name="remove-me.md", storage_path=str(source), media_type="text/markdown",
                            size_bytes=6, sha256="b" * 64, status=DocumentStatus.READY, created_by=user.id)
        session.add(document)
        await session.flush()
        job = Job(type=JobType.DOCUMENT_REMOVAL, status=JobStatus.PENDING,
                  owner_id=user.id, resource_id=document.id)
        session.add(job)
        await session.commit()
        job_id, document_id = job.id, document.id

    store = RecordingStore()
    assert await run_removal(job_id, store=store)
    assert store.deleted == [document_id]
    assert not source.exists()
    async with SessionFactory() as session:
        persisted = await session.get(Document, document_id)
        assert persisted.status == DocumentStatus.REMOVED
