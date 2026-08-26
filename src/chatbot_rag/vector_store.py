from dataclasses import dataclass
from typing import Any
from uuid import UUID, uuid5

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import (
    Distance,
    FieldCondition,
    Filter,
    FilterSelector,
    MatchValue,
    PointStruct,
    VectorParams,
)

from chatbot_rag.config import get_settings


def point_id(document_id: UUID, version: int, chunk_index: int) -> UUID:
    return uuid5(document_id, f"{version}:{chunk_index}")


@dataclass(frozen=True)
class VectorPoint:
    id: UUID
    vector: list[float]
    payload: dict[str, Any]


@dataclass(frozen=True)
class SearchHit:
    point_id: str
    score: float
    payload: dict[str, Any]


class QdrantVectorStore:
    def __init__(self, *, client: AsyncQdrantClient | None = None, collection: str | None = None) -> None:
        settings = get_settings()
        self.client = client or AsyncQdrantClient(url=settings.qdrant_url)
        self.collection = collection or settings.qdrant_collection

    async def ensure_collection(self, dimension: int) -> None:
        if not await self.client.collection_exists(self.collection):
            await self.client.create_collection(
                self.collection,
                vectors_config=VectorParams(size=dimension, distance=Distance.COSINE),
            )

    async def upsert(self, points: list[VectorPoint]) -> None:
        await self.client.upsert(
            self.collection,
            [PointStruct(id=point.id, vector=point.vector, payload=point.payload) for point in points],
            wait=True,
        )

    @staticmethod
    def document_filter(document_id: UUID) -> Filter:
        return Filter(
            must=[FieldCondition(key="document_id", match=MatchValue(value=str(document_id)))]
        )

    async def count(self, document_id: UUID) -> int:
        result = await self.client.count(
            self.collection,
            count_filter=self.document_filter(document_id),
            exact=True,
        )
        return result.count

    async def delete_document(self, document_id: UUID) -> None:
        await self.client.delete(
            self.collection,
            points_selector=FilterSelector(filter=self.document_filter(document_id)),
            wait=True,
        )

    async def search(self, vector: list[float], *, limit: int = 12) -> list[SearchHit]:
        response = await self.client.query_points(
            self.collection,
            query=vector,
            limit=limit,
            with_payload=True,
        )
        return [
            SearchHit(point_id=str(point.id), score=point.score, payload=point.payload or {})
            for point in response.points
        ]

    async def close(self) -> None:
        await self.client.close()
