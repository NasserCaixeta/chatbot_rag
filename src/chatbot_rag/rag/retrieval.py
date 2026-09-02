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


def select_evidence(
    chunks: list[RetrievedChunk],
    *,
    threshold: float,
    limit: int,
    max_per_document: int | None = None,
) -> list[RetrievedChunk]:
    selected: list[RetrievedChunk] = []
    document_counts: dict[str, int] = {}
    for chunk in sorted(chunks, key=lambda item: item.score, reverse=True):
        if chunk.score < threshold:
            continue
        current_count = document_counts.get(chunk.document_id, 0)
        if max_per_document is not None and current_count >= max_per_document:
            continue
        selected.append(chunk)
        document_counts[chunk.document_id] = current_count + 1
        if len(selected) == limit:
            break
    return selected


async def retrieve(question: str, embeddings: EmbeddingProvider, store: QdrantVectorStore,
                   *, threshold: float = 0.65) -> list[RetrievedChunk]:
    vector = await embeddings.embed_query(question)
    hits = await store.search(vector, limit=32)
    candidates = [
        RetrievedChunk(point_id=hit.point_id, score=hit.score, text=str(hit.payload["text"]),
                       document_id=str(hit.payload["document_id"]), title=str(hit.payload["title"]),
                       page=hit.payload.get("page"))
        for hit in hits
    ]
    return select_evidence(candidates, threshold=threshold, limit=12, max_per_document=1)
