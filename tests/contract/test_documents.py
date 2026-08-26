import pytest
from uuid import UUID

from chatbot_rag.db import SessionFactory
from chatbot_rag.models import Document, DocumentStatus


@pytest.mark.asyncio
async def test_only_admin_can_upload_and_list_documents(client, admin_headers, student_headers) -> None:
    student = await client.post(
        "/api/v1/admin/documents",
        files={"file": ("grecia.md", b"# Atenas\nA polis era uma cidade-estado.", "text/markdown")},
        headers={**student_headers, "Idempotency-Key": "upload-student"},
    )
    assert student.status_code == 403

    created = await client.post(
        "/api/v1/admin/documents",
        files={"file": ("grecia.md", b"# Atenas\nA polis era uma cidade-estado.", "text/markdown")},
        headers={**admin_headers, "Idempotency-Key": "upload-admin"},
    )
    assert created.status_code == 202

    replay = await client.post(
        "/api/v1/admin/documents",
        files={"file": ("grecia.md", b"# Atenas\nA polis era uma cidade-estado.", "text/markdown")},
        headers={**admin_headers, "Idempotency-Key": "upload-admin"},
    )
    assert replay.status_code == 202
    assert replay.json()["job_id"] == created.json()["job_id"]

    listing = await client.get("/api/v1/admin/documents", headers=admin_headers)
    assert listing.status_code == 200
    assert len(listing.json()["items"]) == 1


@pytest.mark.asyncio
async def test_admin_can_request_removal_and_retry_failed_ingestion(client, admin_headers) -> None:
    created = await client.post(
        "/api/v1/admin/documents",
        files={"file": ("grecia.md", b"Atenas", "text/markdown")},
        headers={**admin_headers, "Idempotency-Key": "upload-lifecycle"},
    )
    document_id = created.json()["resource_id"]

    removal = await client.delete(
        f"/api/v1/admin/documents/{document_id}",
        headers={**admin_headers, "Idempotency-Key": "remove-lifecycle"},
    )
    assert removal.status_code == 202

    async with SessionFactory() as session:
        document = await session.get(Document, UUID(document_id))
        document.status = DocumentStatus.FAILED
        await session.commit()
    retry = await client.post(
        f"/api/v1/admin/documents/{document_id}/retry",
        headers={**admin_headers, "Idempotency-Key": "retry-lifecycle"},
    )
    assert retry.status_code == 202
