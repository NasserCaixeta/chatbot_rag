import pytest

from chatbot_rag.documents.storage import UnsupportedDocument, validate_document


def test_rejects_extension_when_content_is_not_pdf() -> None:
    with pytest.raises(UnsupportedDocument):
        validate_document(filename="fake.pdf", content=b"plain text")


def test_accepts_utf8_markdown() -> None:
    result = validate_document(filename="grecia.md", content="# Atenas".encode())
    assert result.media_type == "text/markdown"


def test_accepts_utf8_html() -> None:
    result = validate_document(filename="grecia.html", content=b"<h1>Atenas</h1>")
    assert result.media_type == "text/html"


def test_rejects_unknown_extension() -> None:
    with pytest.raises(UnsupportedDocument):
        validate_document(filename="grecia.exe", content=b"MZ")
