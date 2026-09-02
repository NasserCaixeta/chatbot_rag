from chatbot_rag.rag.overviews import build_canonical_overview
from chatbot_rag.rag.retrieval import RetrievedChunk


def evidence() -> list[RetrievedChunk]:
    return [
        RetrievedChunk(point_id=f"point-{section}", score=0.9, text="conteúdo",
                       document_id=f"doc-{section}", title=f"{section}_tema.md", page=None)
        for section in ("01", "02", "03", "04", "05", "06", "07", "08", "09", "10")
    ]


def test_complete_history_request_uses_grounded_canonical_overview() -> None:
    answer = build_canonical_overview(
        "Faça um resumo completo da história da Grécia Antiga", evidence(), "pt"
    )

    assert answer is not None
    assert "minoicos floresceram em Creta" in answer
    assert "pólis a partir do século VIII" in answer
    assert "Guerra do Peloponeso" in answer
    assert "hegemonia macedônica" in answer
    assert "[point-01]" in answer
    assert "[point-10]" in answer


def test_specific_question_still_uses_generative_rag() -> None:
    assert build_canonical_overview("O que era uma pólis?", evidence(), "pt") is None


def test_overview_requires_all_thematic_sources() -> None:
    assert build_canonical_overview(
        "Dê uma visão geral da Grécia Antiga", evidence()[:-1], "pt"
    ) is None
