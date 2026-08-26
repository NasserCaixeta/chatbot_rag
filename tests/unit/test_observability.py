from chatbot_rag.observability import redact_event


def test_sensitive_fields_are_redacted_recursively() -> None:
    event = redact_event(
        None,
        None,
        {
            "token": "secret",
            "password": "secret",
            "question": "conteudo da pergunta",
            "nested": {"answer": "conteudo da resposta", "request_id": "safe"},
            "event": "login",
        },
    )

    assert event["token"] == event["password"] == "[REDACTED]"
    assert event["question"] == "[REDACTED]"
    assert event["nested"]["answer"] == "[REDACTED]"
    assert event["nested"]["request_id"] == "safe"
    assert event["event"] == "login"
