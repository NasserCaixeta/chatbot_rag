from chatbot_rag.rag.routing import RagRoute, classify_rag_route


def test_complete_or_multi_topic_questions_use_deep_rag() -> None:
    assert classify_rag_route(
        "Faça um resumo completo da história da Grécia Antiga"
    ) is RagRoute.DEEP
    assert classify_rag_route(
        "Compare política, sociedade, guerras e religião na Grécia"
    ) is RagRoute.DEEP


def test_specific_question_uses_fast_rag() -> None:
    assert classify_rag_route("O que era uma pólis?") is RagRoute.FAST
