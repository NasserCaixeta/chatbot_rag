import pytest

from chatbot_rag.models import EducationLevel
from chatbot_rag.rag.citations import InvalidCitation, add_fallback_citation, validate_citations
from chatbot_rag.rag.prompts import build_generation_request, insufficiency_message
from chatbot_rag.rag.retrieval import RetrievedChunk, select_evidence


def chunk(identifier: str, score: float) -> RetrievedChunk:
    return RetrievedChunk(point_id=identifier, score=score, text=f"text {identifier}",
                          document_id="doc", title="História", page=1)


def test_low_similarity_returns_no_evidence() -> None:
    assert select_evidence([chunk("p1", 0.31)], threshold=0.70, limit=5) == []


def test_selection_is_sorted_and_limited_to_five() -> None:
    selected = select_evidence([chunk(str(i), 0.8 + i / 100) for i in range(12)], threshold=0.7, limit=5)
    assert len(selected) == 5
    assert selected[0].score > selected[-1].score


def test_prompt_adapts_level_and_keeps_evidence_separate() -> None:
    request = build_generation_request("O que era uma pólis?", [chunk("p1", 0.9)],
                                       EducationLevel.ELEMENTARY, "pt")
    assert "linguagem simples" in request.system
    assert "250 palavras" in request.system
    assert "text p1" not in request.system
    assert request.evidence == ["[p1] text p1"]


def test_no_evidence_message_is_localized() -> None:
    assert "evidence" in insufficiency_message("en").casefold()
    assert "evidência" in insufficiency_message("pt").casefold()


def test_citations_must_come_from_retrieved_points() -> None:
    evidence = [chunk("p1", 0.9)]
    assert validate_citations(["p1"], evidence)[0].title == "História"
    with pytest.raises(InvalidCitation, match="at least one"):
        validate_citations([], evidence)
    with pytest.raises(InvalidCitation):
        validate_citations(["invented"], evidence)


def test_missing_citation_uses_best_retrieved_point() -> None:
    evidence = [chunk("best", 0.9), chunk("second", 0.8)]

    assert add_fallback_citation("Resposta.", evidence) == "Resposta. [best]"
    assert add_fallback_citation("Resposta [second].", evidence) == "Resposta [second]."
