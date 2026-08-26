from dataclasses import dataclass

from chatbot_rag.providers.contracts import EmbeddingProvider
from chatbot_rag.vector_store import QdrantVectorStore


@dataclass(frozen=True)
class RetrievedChunk:
    point_id: str
    score: float
    text: str
    document_id: str
    title: str
    page: int | None


def select_evidence(chunks: list[RetrievedChunk], *, threshold: float, limit: int) -> list[RetrievedChunk]:
    return sorted((chunk for chunk in chunks if chunk.score >= threshold),
                  key=lambda chunk: chunk.score, reverse=True)[:limit]


async def retrieve(question: str, embeddings: EmbeddingProvider, store: QdrantVectorStore,
                   *, threshold: float = 0.70) -> list[RetrievedChunk]:
    vector = await embeddings.embed_query(question)
    hits = await store.search(vector, limit=12)
    candidates = [
        RetrievedChunk(point_id=hit.point_id, score=hit.score, text=str(hit.payload["text"]),
                       document_id=str(hit.payload["document_id"]), title=str(hit.payload["title"]),
                       page=hit.payload.get("page"))
        for hit in hits
    ]
    return select_evidence(candidates, threshold=threshold, limit=5)

