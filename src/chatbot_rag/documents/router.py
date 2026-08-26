from pathlib import Path
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, File, Header, HTTPException, UploadFile, status
from redis.asyncio import Redis
from sqlalchemy import select

from chatbot_rag.auth.dependencies import AdminUser, SessionDependency
from chatbot_rag.celery_app import celery_app
from chatbot_rag.config import get_settings
from chatbot_rag.documents.schemas import AcceptedDocumentJob, DocumentPage, DocumentRead
from chatbot_rag.documents.storage import (
    DocumentTooLarge,
    UnsupportedDocument,
    finalize_upload,
    store_temporary,
)
from chatbot_rag.idempotency.errors import IdempotencyConflict, InvalidIdempotencyKey
from chatbot_rag.idempotency.fingerprint import request_fingerprint
from chatbot_rag.idempotency.service import IdempotencyService
from chatbot_rag.models import Document, DocumentStatus, Job, JobStatus, JobType

router = APIRouter(prefix="/admin/documents", tags=["admin-documents"])


@router.post("", response_model=AcceptedDocumentJob, status_code=status.HTTP_202_ACCEPTED)
async def upload_document(
    admin: AdminUser,
    session: SessionDependency,
    file: Annotated[UploadFile, File()],
    idempotency_key: Annotated[str, Header(alias="Idempotency-Key")],
) -> AcceptedDocumentJob:
    try:
        upload = await store_temporary(file)
    except DocumentTooLarge:
        raise HTTPException(status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE, detail="file exceeds upload limit") from None
    except UnsupportedDocument as error:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(error)) from None

    fingerprint = request_fingerprint(
        {"filename": upload.original_name, "size": upload.size_bytes, "sha256": upload.sha256}
    )
    finalized_path: Path | None = None

    async def create(session):
        nonlocal finalized_path
        finalized_path = finalize_upload(upload)
        document = Document(
            original_name=upload.original_name,
            storage_path=str(finalized_path),
            media_type=upload.media_type,
            size_bytes=upload.size_bytes,
            sha256=upload.sha256,
            status=DocumentStatus.UPLOADED,
            created_by=admin.id,
        )
        session.add(document)
        await session.flush()
        job = Job(
            type=JobType.INGESTION,
            status=JobStatus.PENDING,
            owner_id=admin.id,
            resource_id=document.id,
        )
        session.add(job)
        await session.flush()
        return job, {"resource_id": str(document.id)}

    redis = Redis.from_url(get_settings().redis_cache_url, decode_responses=True)
    try:
        result = await IdempotencyService(redis).execute(
            session,
            user_id=admin.id,
            operation="document.upload",
            key=idempotency_key,
            fingerprint=fingerprint,
            create=create,
        )
    except IdempotencyConflict:
        upload.temporary_path.unlink(missing_ok=True)
        if finalized_path is not None:
            finalized_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="idempotency key payload mismatch") from None
    except InvalidIdempotencyKey:
        upload.temporary_path.unlink(missing_ok=True)
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="invalid idempotency key") from None
    finally:
        await redis.aclose()

    if result.replayed:
        upload.temporary_path.unlink(missing_ok=True)
        if finalized_path is not None:
            finalized_path.unlink(missing_ok=True)
    else:
        celery_app.send_task("chatbot_rag.documents.tasks.ingest_document", args=[str(result.job_id)])
    return AcceptedDocumentJob(
        job_id=result.job_id,
        resource_id=UUID(result.result_reference["resource_id"]),
    )


@router.get("", response_model=DocumentPage)
async def list_documents(_admin: AdminUser, session: SessionDependency) -> DocumentPage:
    documents = list((await session.scalars(select(Document).order_by(Document.created_at.desc()))).all())
    return DocumentPage(items=[DocumentRead.model_validate(document) for document in documents])


@router.get("/{document_id}", response_model=DocumentRead)
async def document_detail(document_id: UUID, _admin: AdminUser, session: SessionDependency) -> DocumentRead:
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="document not found")
    return DocumentRead.model_validate(document)


async def _request_document_job(*, document: Document, admin_id: UUID, job_type: JobType,
                                operation: str, key: str, session, task_name: str,
                                require_failed: bool = False) -> AcceptedDocumentJob:
    async def create(session):
        if require_failed and document.status != DocumentStatus.FAILED:
            raise ValueError("only failed documents can be retried")
        if require_failed:
            document.status = DocumentStatus.UPLOADED
            document.ingestion_version += 1
            document.error = None
        job = Job(type=job_type, status=JobStatus.PENDING, owner_id=admin_id, resource_id=document.id)
        session.add(job)
        await session.flush()
        return job, {"resource_id": str(document.id)}

    redis = Redis.from_url(get_settings().redis_cache_url, decode_responses=True)
    try:
        result = await IdempotencyService(redis).execute(
            session, user_id=admin_id, operation=operation, key=key,
            fingerprint=request_fingerprint({"document_id": str(document.id), "operation": operation}),
            create=create)
    except IdempotencyConflict:
        raise HTTPException(status_code=409, detail="idempotency key payload mismatch") from None
    except InvalidIdempotencyKey:
        raise HTTPException(status_code=422, detail="invalid idempotency key") from None
    except ValueError as error:
        await session.rollback()
        raise HTTPException(status_code=409, detail=str(error)) from None
    finally:
        await redis.aclose()
    if not result.replayed:
        celery_app.send_task(task_name, args=[str(result.job_id)])
    return AcceptedDocumentJob(job_id=result.job_id, resource_id=document.id)


@router.delete("/{document_id}", response_model=AcceptedDocumentJob,
               status_code=status.HTTP_202_ACCEPTED)
async def request_removal(document_id: UUID, admin: AdminUser, session: SessionDependency,
                          idempotency_key: Annotated[str, Header(alias="Idempotency-Key")]) -> AcceptedDocumentJob:
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="document not found")
    return await _request_document_job(
        document=document, admin_id=admin.id, job_type=JobType.DOCUMENT_REMOVAL,
        operation="document.remove", key=idempotency_key, session=session,
        task_name="chatbot_rag.documents.tasks.remove_document")


@router.post("/{document_id}/retry", response_model=AcceptedDocumentJob,
             status_code=status.HTTP_202_ACCEPTED)
async def retry_ingestion(document_id: UUID, admin: AdminUser, session: SessionDependency,
                          idempotency_key: Annotated[str, Header(alias="Idempotency-Key")]) -> AcceptedDocumentJob:
    document = await session.get(Document, document_id)
    if document is None:
        raise HTTPException(status_code=404, detail="document not found")
    return await _request_document_job(
        document=document, admin_id=admin.id, job_type=JobType.INGESTION,
        operation="document.retry", key=idempotency_key, session=session,
        task_name="chatbot_rag.documents.tasks.ingest_document", require_failed=True)
