from chatbot_rag.documents.extractors import extract_document


def test_extracts_visible_html_without_scripts(tmp_path) -> None:
    source = tmp_path / "grecia.html"
    source.write_text(
        "<html><head><style>hidden</style></head><body><h1>Atenas</h1>"
        "<p>Uma pólis grega.</p><script>ignore()</script></body></html>",
        encoding="utf-8",
    )

    blocks = extract_document(source, "text/html")

    assert len(blocks) == 1
    assert "Atenas" in blocks[0].text
    assert "Uma pólis grega" in blocks[0].text
    assert "hidden" not in blocks[0].text
    assert "ignore" not in blocks[0].text
