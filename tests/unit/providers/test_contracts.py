import json

import httpx
import pytest

from chatbot_rag.config import Settings
from chatbot_rag.providers.contracts import GenerationRequest
from chatbot_rag.providers.factory import create_llm_provider
from chatbot_rag.providers.ollama import OllamaLLMProvider
from chatbot_rag.providers.sentence_transformers import SentenceTransformerEmbeddingProvider


def test_generation_request_keeps_sources_separate_from_instructions() -> None:
    request = GenerationRequest(
        system="answer only from evidence",
        evidence=["source text"],
        question="question",
    )

    assert request.evidence == ["source text"]
    assert "source text" not in request.system


def test_factory_selects_the_deep_model() -> None:
    provider = create_llm_provider(
        Settings(llm_model="small", deep_llm_model="large"), deep=True
    )

    assert provider.model_name == "large"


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


@pytest.mark.asyncio
async def test_ollama_does_not_add_competing_numeric_citation_ids() -> None:
    captured: dict = {}

    async def handler(request: httpx.Request) -> httpx.Response:
        captured.update(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": "Resposta [source-id]."}})

    client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    provider = OllamaLLMProvider(client=client, base_url="http://ollama", model_name="test")
    await provider.generate(
        GenerationRequest(system="cite", evidence=["[source-id] texto"], question="pergunta")
    )
    user_content = captured["messages"][1]["content"]

    assert "<evidence>[source-id] texto</evidence>" in user_content
    assert 'index="1"' not in user_content
    assert captured["keep_alive"] == "30m"
    assert captured["options"]["num_ctx"] == 4096
    assert captured["options"]["num_predict"] == 512
    await client.aclose()
