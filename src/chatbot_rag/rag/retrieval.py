from dataclasses import dataclass

from chatbot_rag.providers.contracts import EmbeddingProvider
from chatbot_rag.vector_store import QdrantVectorStore


DEEP_SEARCH_QUERIES = (
    "civilização minoica em Creta, civilização micênica e colapso da Idade do Bronze",
    "formação das pólis, democracia de Atenas, governo e sociedade de Esparta",
    "sociedade, cidadania, mulheres, escravidão, agricultura, comércio e colonização gregos",
    "Guerras Greco-Persas e Guerra do Peloponeso entre Atenas e Esparta",
    "religião, mitologia, santuários, filosofia, teatro, literatura, ciência e arte gregas",
    "Macedônia, Filipe II, Alexandre e os reinos do período helenístico",
)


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
    hits = await store.search(vector, limit=16)
    candidates = [
        RetrievedChunk(point_id=hit.point_id, score=hit.score, text=str(hit.payload["text"]),
                       document_id=str(hit.payload["document_id"]), title=str(hit.payload["title"]),
                       page=hit.payload.get("page"))
        for hit in hits
    ]
    return select_evidence(candidates, threshold=threshold, limit=4, max_per_document=1)


async def retrieve_deep(
    question: str,
    embeddings: EmbeddingProvider,
    store: QdrantVectorStore,
    *,
    threshold: float = 0.60,
    limit: int = 12,
) -> list[RetrievedChunk]:
    queries = (question, *DEEP_SEARCH_QUERIES)
    selected: list[RetrievedChunk] = []
    selected_points: set[str] = set()
    document_counts: dict[str, int] = {}

    for query in queries:
        vector = await embeddings.embed_query(query)
        hits = await store.search(vector, limit=16)
        candidates = [
            RetrievedChunk(
                point_id=hit.point_id,
                score=hit.score,
                text=str(hit.payload["text"]),
                document_id=str(hit.payload["document_id"]),
                title=str(hit.payload["title"]),
                page=hit.payload.get("page"),
            )
            for hit in hits
        ]
        for chunk in select_evidence(
            candidates, threshold=threshold, limit=3, max_per_document=1
        ):
            if chunk.point_id in selected_points:
                continue
            if document_counts.get(chunk.document_id, 0) >= 2:
                continue
            selected.append(chunk)
            selected_points.add(chunk.point_id)
            document_counts[chunk.document_id] = document_counts.get(chunk.document_id, 0) + 1
            if len(selected) == limit:
                return selected
    return selected
