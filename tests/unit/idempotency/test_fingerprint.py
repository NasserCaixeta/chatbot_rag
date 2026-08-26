from chatbot_rag.idempotency.fingerprint import request_fingerprint


def test_object_key_order_does_not_change_fingerprint() -> None:
    first = {"question": "Quem foi Sócrates?", "conversation_id": "1"}
    second = {"conversation_id": "1", "question": "Quem foi Sócrates?"}

    assert request_fingerprint(first) == request_fingerprint(second)


def test_different_question_changes_fingerprint() -> None:
    assert request_fingerprint({"question": "Sócrates"}) != request_fingerprint(
        {"question": "Platão"}
    )
