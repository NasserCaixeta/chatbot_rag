import pytest

from chatbot_rag.models import EducationLevel
from chatbot_rag.rag.citations import (
    InvalidCitation,
    add_fallback_citation,
    strip_citation_markers,
    validate_citations,
)
from chatbot_rag.rag.prompts import (
    build_deep_generation_request,
    build_generation_request,
    expand_deep_citation_aliases,
    insufficiency_message,
)
from chatbot_rag.rag.retrieval import RetrievedChunk, retrieve, retrieve_deep, select_evidence
from chatbot_rag.vector_store import SearchHit


def chunk(identifier: str, score: float, document_id: str = "doc") -> RetrievedChunk:
    return RetrievedChunk(point_id=identifier, score=score, text=f"text {identifier}",
                          document_id=document_id, title="História", page=1)


def test_low_similarity_returns_no_evidence() -> None:
    assert select_evidence([chunk("p1", 0.31)], threshold=0.70, limit=5) == []


def test_selection_is_sorted_and_limited_to_five() -> None:
    selected = select_evidence(
        [chunk(str(i), 0.8 + i / 100, document_id=f"doc-{i}") for i in range(12)],
        threshold=0.7,
        limit=5,
    )
    assert len(selected) == 5
    assert selected[0].score > selected[-1].score


def test_selection_limits_repeated_chunks_from_the_same_document() -> None:
    candidates = [chunk(f"a-{i}", 0.99 - i / 100, document_id="a") for i in range(5)]
    candidates += [chunk("b", 0.90, document_id="b"), chunk("c", 0.89, document_id="c")]

    selected = select_evidence(candidates, threshold=0.7, limit=6, max_per_document=2)

    assert [item.point_id for item in selected] == ["a-0", "a-1", "b", "c"]


def test_prompt_adapts_level_and_keeps_evidence_separate() -> None:
    request = build_generation_request("O que era uma pólis?", [chunk("p1", 0.9)],
                                       EducationLevel.ELEMENTARY, "pt")
    assert "linguagem simples" in request.system
    assert "180 palavras" in request.system
    assert "seis tópicos" in request.system
    assert "cada parágrafo" in request.system
    assert "text p1" not in request.system
    assert request.evidence == ["[p1] Fonte: História. Trecho: text p1"]


def test_deep_citation_aliases_expand_to_retrieved_point_ids() -> None:
    sources = [chunk("uuid-one", 0.9), chunk("uuid-two", 0.8)]

    answer = expand_deep_citation_aliases("Texto [S1, S2] e [S99].", sources)

    assert answer == "Texto [uuid-one] [uuid-two] e ."


def test_prompt_limits_each_evidence_excerpt_to_fit_diverse_sources() -> None:
    source = RetrievedChunk(point_id="long", score=0.9, text="x" * 2_000,
                            document_id="doc", title="História", page=1)

    request = build_generation_request("Síntese", [source], EducationLevel.HIGH_SCHOOL, "pt")

    assert request.evidence == [f"[long] Fonte: História. Trecho: {'x' * 700}"]


def test_deep_prompt_allows_a_longer_grounded_synthesis() -> None:
    request = build_deep_generation_request(
        "Panorama", [chunk("p1", 0.9)], EducationLevel.UNIVERSITY, "pt"
    )

    assert "300 e 420 palavras" in request.system
    assert "exatamente seis seções" in request.system
    assert "precisão" in request.system
    assert request.evidence == ["[S1] Fonte: História. Trecho: text p1"]


class CountingEmbeddings:
    model_name = "counting"
    dimension = 2

    def __init__(self) -> None:
        self.queries: list[str] = []

    async def embed_query(self, text: str) -> list[float]:
        self.queries.append(text)
        return [float(len(self.queries)), 0.0]


class RepeatingStore:
    async def search(self, vector: list[float], *, limit: int = 12) -> list[SearchHit]:
        query_number = int(vector[0])
        return [
            SearchHit(
                point_id=f"point-{query_number}-{index}",
                score=0.9 - index / 100,
                payload={
                    "text": f"evidence {query_number}-{index}",
                    "document_id": f"doc-{index}",
                    "title": f"{index:02}_tema.md",
                },
            )
            for index in range(5)
        ]


@pytest.mark.asyncio
async def test_fast_retrieval_keeps_only_four_distinct_documents() -> None:
    selected = await retrieve("O que era uma pólis?", CountingEmbeddings(), RepeatingStore())

    assert len(selected) == 4
    assert len({item.document_id for item in selected}) == 4


@pytest.mark.asyncio
async def test_deep_retrieval_runs_thematic_searches_and_limits_document_repetition() -> None:
    embeddings = CountingEmbeddings()

    selected = await retrieve_deep("História completa", embeddings, RepeatingStore())

    assert len(embeddings.queries) == 7
    assert len(selected) == 6
    assert all(
        sum(item.document_id == document_id for item in selected) <= 2
        for document_id in {item.document_id for item in selected}
    )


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


def test_internal_citation_markers_are_removed_from_displayed_answer() -> None:
    answer = "Primeiro fato [one].\n\nSegundo fato [two] [one]."

    assert strip_citation_markers(answer, ["one", "two"]) == "Primeiro fato.\n\nSegundo fato."
