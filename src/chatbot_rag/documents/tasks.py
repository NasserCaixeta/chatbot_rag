from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID

from chatbot_rag.celery_app import celery_app
from chatbot_rag.config import get_settings
from chatbot_rag.db import SessionFactory
from chatbot_rag.documents.chunking import chunk_blocks
from chatbot_rag.documents.extractors import extract_document
from chatbot_rag.jobs.service import (
    claim_job,
    complete_job,
    fail_job,
    retry_delay_seconds,
    schedule_job_retry,
)
from chatbot_rag.models import Document, DocumentStatus, Job
from chatbot_rag.providers.contracts import EmbeddingProvider
from chatbot_rag.vector_store import QdrantVectorStore, VectorPoint, point_id
from chatbot_rag.worker_runtime import run_async_task


async def run_ingestion(job_id: UUID, *, embedding_provider: EmbeddingProvider, store: QdrantVectorStore) -> bool:
    async with SessionFactory() as session:
        job = await claim_job(session, job_id)
        if job is None:
            return False
        document = await session.get(Document, job.resource_id)
        if document is None:
            await fail_job(session, job_id, "document not found")
            return False
        try:
            document.status = DocumentStatus.EXTRACTING
            await session.commit()
            blocks = extract_document(Path(document.storage_path), document.media_type)
            chunks = chunk_blocks(blocks, tokenizer=str.split, target_tokens=700, overlap_tokens=100)
            if not chunks:
                raise ValueError("document contains no indexable text")
            document.status = DocumentStatus.EMBEDDING
            await session.commit()
            vectors = await embedding_provider.embed_documents([chunk.text for chunk in chunks])
            await store.ensure_collection(embedding_provider.dimension)
            await store.upsert([
                VectorPoint(
                    id=point_id(document.id, document.ingestion_version, chunk.index),
                    vector=vector,
                    payload={"document_id": str(document.id), "title": document.original_name,
                             "page": chunk.page, "text": chunk.text, "language": "und",
                             "chunk_index": chunk.index, "ingestion_version": document.ingestion_version,
                             "embedding_model": embedding_provider.model_name},
                )
                for chunk, vector in zip(chunks, vectors, strict=True)
            ])
            indexed_count = await store.count(document.id)
            if indexed_count != len(chunks):
                raise RuntimeError("vector count does not match extracted chunks")
            document.status = DocumentStatus.READY
            document.chunk_count = indexed_count
            document.page_count = max((block.page or 0 for block in blocks), default=0)
            await session.commit()
            await complete_job(session, job_id, {"document_id": str(document.id), "chunks": indexed_count})
            return True
        except Exception:
            document.status = DocumentStatus.FAILED
            document.error = "document ingestion failed"
            await session.commit()
            await fail_job(session, job_id, "document ingestion failed")
            raise


async def _prepare_ingestion_retry(job_id: UUID, delay: float) -> None:
    async with SessionFactory() as session:
        job = await session.get(Job, job_id)
        if job is None or not await schedule_job_retry(session, job_id, delay_seconds=delay):
            return
        document = await session.get(Document, job.resource_id)
        if document is not None:
            document.status = DocumentStatus.UPLOADED
            document.error = None
            await session.commit()


@celery_app.task(bind=True, name="chatbot_rag.documents.tasks.ingest_document", max_retries=3)
def ingest_document(self, job_id: str) -> bool:
    from chatbot_rag.providers.factory import create_embedding_provider

    async def execute() -> bool:
        store = QdrantVectorStore()
        try:
            return await run_ingestion(UUID(job_id), embedding_provider=create_embedding_provider(), store=store)
        finally:
            await store.close()

    try:
        return run_async_task(execute())
    except Exception as error:
        if self.request.retries >= self.max_retries:
            raise
        delay = retry_delay_seconds(self.request.retries + 1)
        run_async_task(_prepare_ingestion_retry(UUID(job_id), delay))
        raise self.retry(exc=error, countdown=delay) from error


async def run_removal(job_id: UUID, *, store: QdrantVectorStore) -> bool:
    async with SessionFactory() as session:
        job = await claim_job(session, job_id)
        if job is None:
            return False
        document = await session.get(Document, job.resource_id)
        if document is None:
            await fail_job(session, job_id, "document not found")
            return False
        try:
            await store.delete_document(document.id)
            upload_root = Path(get_settings().upload_dir).resolve()
            stored_path = Path(document.storage_path).resolve()
            if not stored_path.is_relative_to(upload_root):
                raise ValueError("stored document path is outside upload directory")
            stored_path.unlink(missing_ok=True)
            document.status = DocumentStatus.REMOVED
            document.removed_at = datetime.now(UTC)
            await session.commit()
            await complete_job(session, job_id, {"document_id": str(document.id)})
            return True
        except Exception:
            await fail_job(session, job_id, "document removal failed")
            raise


async def _prepare_removal_retry(job_id: UUID, delay: float) -> None:
    async with SessionFactory() as session:
        await schedule_job_retry(session, job_id, delay_seconds=delay)


@celery_app.task(bind=True, name="chatbot_rag.documents.tasks.remove_document", max_retries=3)
def remove_document(self, job_id: str) -> bool:
    async def execute() -> bool:
        store = QdrantVectorStore()
        try:
            return await run_removal(UUID(job_id), store=store)
        finally:
            await store.close()
    try:
        return run_async_task(execute())
    except Exception as error:
        if self.request.retries >= self.max_retries:
            raise
        delay = retry_delay_seconds(self.request.retries + 1)
        run_async_task(_prepare_removal_retry(UUID(job_id), delay))
        raise self.retry(exc=error, countdown=delay) from error
