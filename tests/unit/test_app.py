from fastapi.testclient import TestClient

from chatbot_rag.main import create_app


def test_application_exposes_versioned_openapi() -> None:
    client = TestClient(create_app())
    response = client.get("/openapi.json")

    assert response.status_code == 200
    assert response.json()["info"]["title"] == "Ancient Greece Student Chatbot"
