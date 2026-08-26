from chatbot_rag.main import create_app


def test_application_exposes_versioned_openapi() -> None:
    schema = create_app().openapi()

    assert schema["info"]["title"] == "Ancient Greece Student Chatbot"
