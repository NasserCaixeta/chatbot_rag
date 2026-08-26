import re
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from qdrant_client import AsyncQdrantClient

from chatbot_rag.documents.tasks import run_ingestion, run_removal
from chatbot_rag.providers.contracts import GenerationRequest
from chatbot_rag.rag.tasks import run_chat
from chatbot_rag.vector_store import QdrantVectorStore


class DeterministicEmbeddings:
    dimension = 3
    model_name = "deterministic-e2e"

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [[1.0, 0.0, 0.0] for _ in texts]

    async def embed_query(self, text: str) -> list[float]:
        return [1.0, 0.0, 0.0]


class DeterministicLLM:
    name = "deterministic-e2e"
    model_name = "grounded-fixture"

    async def generate(self, request: GenerationRequest) -> str:
        point_id = re.match(r"\[([^]]+)]", request.evidence[0]).group(1)
        return f"Uma pólis era uma cidade-estado da Grécia Antiga [{point_id}]."


@pytest.mark.asyncio
async def test_admin_ingests_and_student_receives_cited_answer(
    client, admin_headers, student_headers, monkeypatch
) -> None:
    monkeypatch.setattr("chatbot_rag.documents.router.celery_app.send_task", lambda *args, **kwargs: None)
    monkeypatch.setattr("chatbot_rag.chat.router.celery_app.send_task", lambda *args, **kwargs: None)
    fixture = Path(__file__).parents[1] / "fixtures" / "ancient_greece.md"

    upload = await client.post(
        "/api/v1/admin/documents",
        files={"file": (fixture.name, fixture.read_bytes(), "text/markdown")},
        headers={**admin_headers, "Idempotency-Key": "upload-e2e"},
    )
    assert upload.status_code == 202

    qdrant = AsyncQdrantClient(url="http://localhost:6333")
    collection = f"test_e2e_{uuid4().hex}"
    store = QdrantVectorStore(client=qdrant, collection=collection)
    try:
        assert await run_ingestion(
            UUID(upload.json()["job_id"]), embedding_provider=DeterministicEmbeddings(), store=store
        )

        conversation = await client.post("/api/v1/conversations", headers=student_headers)
        question = await client.post(
            f"/api/v1/conversations/{conversation.json()['id']}/messages",
            json={"question": "O que era uma pólis?"},
            headers={**student_headers, "Idempotency-Key": "question-e2e"},
        )
        assert question.status_code == 202
        assert await run_chat(
            UUID(question.json()["job_id"]),
            embeddings=DeterministicEmbeddings(),
            llm=DeterministicLLM(),
            store=store,
        )

        result = await client.get(
            f"/api/v1/jobs/{question.json()['job_id']}", headers=student_headers
        )
        assert result.status_code == 200
        assert result.json()["status"] == "completed"
        assert "cidade-estado" in result.json()["result"]["answer"]
        assert result.json()["result"]["sources"][0]["title"] == "ancient_greece.md"

        document_id = UUID(upload.json()["resource_id"])
        removal = await client.delete(
            f"/api/v1/admin/documents/{document_id}",
            headers={**admin_headers, "Idempotency-Key": "remove-e2e"},
        )
        assert removal.status_code == 202
        assert await run_removal(UUID(removal.json()["job_id"]), store=store)
        assert await store.count(document_id) == 0
        detail = await client.get(
            f"/api/v1/admin/documents/{document_id}", headers=admin_headers
        )
        assert detail.json()["status"] == "removed"
    finally:
        if await qdrant.collection_exists(collection):
            await qdrant.delete_collection(collection)
        await qdrant.close()
