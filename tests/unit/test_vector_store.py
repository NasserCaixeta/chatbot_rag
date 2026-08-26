from uuid import UUID

from chatbot_rag.vector_store import point_id


def test_point_id_is_deterministic_and_versioned() -> None:
    document_id = UUID("00000000-0000-0000-0000-000000000123")

    assert point_id(document_id, 1, 4) == point_id(document_id, 1, 4)
    assert point_id(document_id, 1, 4) != point_id(document_id, 2, 4)
