import pytest


@pytest.mark.asyncio
async def test_student_cannot_read_another_students_conversation(
    client,
    student_headers,
    second_student_headers,
) -> None:
    created = await client.post("/api/v1/conversations", headers=student_headers)
    assert created.status_code == 201

    response = await client.get(
        f"/api/v1/conversations/{created.json()['id']}",
        headers=second_student_headers,
    )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_student_can_list_only_owned_conversations(client, student_headers) -> None:
    first = await client.post("/api/v1/conversations", headers=student_headers)
    second = await client.post("/api/v1/conversations", headers=student_headers)

    response = await client.get("/api/v1/conversations", headers=student_headers)

    assert response.status_code == 200
    assert {item["id"] for item in response.json()["items"]} == {
        first.json()["id"],
        second.json()["id"],
    }


def test_openapi_has_no_conversation_update_or_delete() -> None:
    from chatbot_rag.main import create_app

    operations = create_app().openapi()["paths"]["/api/v1/conversations/{conversation_id}"]
    assert "patch" not in operations
    assert "delete" not in operations
