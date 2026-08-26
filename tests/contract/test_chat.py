import pytest


@pytest.mark.asyncio
async def test_replayed_question_returns_original_job(client, student_headers) -> None:
    conversation = await client.post("/api/v1/conversations", headers=student_headers)
    conversation_id = conversation.json()["id"]
    headers = {**student_headers, "Idempotency-Key": "question-123"}
    payload = {"question": "Quem foi Sócrates?"}

    first = await client.post(f"/api/v1/conversations/{conversation_id}/messages",
                              json=payload, headers=headers)
    second = await client.post(f"/api/v1/conversations/{conversation_id}/messages",
                               json=payload, headers=headers)

    assert first.status_code == second.status_code == 202
    assert first.json()["job_id"] == second.json()["job_id"]

    conflict = await client.post(
        f"/api/v1/conversations/{conversation_id}/messages",
        json={"question": "Quem foi Platão?"},
        headers=headers,
    )
    assert conflict.status_code == 409
