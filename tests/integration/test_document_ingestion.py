from pathlib import Path

import pytest
from qdrant_client import AsyncQdrantClient

from chatbot_rag.db import SessionFactory
from chatbot_rag.documents.tasks import run_ingestion
from chatbot_rag.models import (
    Document,
    DocumentStatus,
    EducationLevel,
    Job,
    JobStatus,
    JobType,
    User,
    UserRole,
)
from chatbot_rag.vector_store import QdrantVectorStore


class FakeEmbeddingProvider:
    dimension = 3
    model_name = "fake-embedding"

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, float(index), 0.0] for index, _text in enumerate(texts)]

    async def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0]


@pytest.mark.asyncio
async def test_repeated_ingestion_upserts_same_points(clean_database, tmp_path: Path) -> None:
    source = tmp_path / "grecia.md"
    source.write_text("Atenas era uma pólis. " * 900, encoding="utf-8")
    async with SessionFactory() as session:
        user = User(name="Admin", email="admin@x.test", password_hash="x", role=UserRole.ADMIN,
                    education_level=EducationLevel.UNIVERSITY)
        session.add(user)
        await session.flush()
        document = Document(original_name="grecia.md", storage_path=str(source), media_type="text/markdown",
                            size_bytes=source.stat().st_size, sha256="a" * 64,
                            status=DocumentStatus.UPLOADED, created_by=user.id)
        session.add(document)
        await session.flush()
        job = Job(type=JobType.INGESTION, status=JobStatus.PENDING, owner_id=user.id, resource_id=document.id)
        session.add(job)
        await session.commit()
        job_id, document_id = job.id, document.id

    client = AsyncQdrantClient(url="http://localhost:6333")
    collection = "test_document_ingestion"
    if await client.collection_exists(collection):
        await client.delete_collection(collection)
    store = QdrantVectorStore(client=client, collection=collection)
    await run_ingestion(job_id, embedding_provider=FakeEmbeddingProvider(), store=store)
    first_count = await store.count(document_id)
    await run_ingestion(job_id, embedding_provider=FakeEmbeddingProvider(), store=store)

    assert first_count > 0
    assert await store.count(document_id) == first_count
    async with SessionFactory() as session:
        persisted = await session.get(Document, document_id)
        assert persisted is not None
        assert persisted.status == DocumentStatus.READY
        assert persisted.chunk_count == first_count
    await client.delete_collection(collection)
    await client.close()
