import pytest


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
