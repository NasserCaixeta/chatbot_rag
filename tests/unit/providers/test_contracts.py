import pytest

from chatbot_rag.providers.contracts import GenerationRequest
from chatbot_rag.providers.sentence_transformers import SentenceTransformerEmbeddingProvider


def test_generation_request_keeps_sources_separate_from_instructions() -> None:
    request = GenerationRequest(
        system="answer only from evidence",
        evidence=["source text"],
        question="question",
    )

    assert request.evidence == ["source text"]
    assert "source text" not in request.system


@pytest.mark.asyncio
async def test_multilingual_e5_uses_query_and_passage_prefixes() -> None:
    class RecordingModel:
        def __init__(self) -> None:
            self.calls: list[list[str]] = []

        def get_sentence_embedding_dimension(self) -> int:
            return 3

        def encode(self, texts, **_kwargs):
            self.calls.append(texts)
            return [[1.0, 0.0, 0.0] for _ in texts]

    model = RecordingModel()
    provider = SentenceTransformerEmbeddingProvider(model=model)

    await provider.embed_documents(["Atenas"])
    await provider.embed_query("democracia")

    assert model.calls == [["passage: Atenas"], ["query: democracia"]]
    assert provider.dimension == 3
