import asyncio
from typing import Any

from sentence_transformers import SentenceTransformer

from chatbot_rag.config import get_settings


class SentenceTransformerEmbeddingProvider:
    def __init__(self, *, model: Any | None = None, model_name: str | None = None) -> None:
        self._model = model
        self._model_name = model_name or get_settings().embedding_model

    @property
    def model_name(self) -> str:
        return self._model_name

    @property
    def dimension(self) -> int:
        return int(self._get_model().get_sentence_embedding_dimension())

    async def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return await self._encode([f"passage: {text}" for text in texts])

    async def embed_query(self, text: str) -> list[float]:
        vectors = await self._encode([f"query: {text}"])
        return vectors[0]

    async def _encode(self, texts: list[str]) -> list[list[float]]:
        vectors = await asyncio.to_thread(
            self._get_model().encode,
            texts,
            normalize_embeddings=True,
            show_progress_bar=False,
        )
        raw = vectors.tolist() if hasattr(vectors, "tolist") else vectors
        return [[float(value) for value in vector] for vector in raw]

    def _get_model(self) -> Any:
        if self._model is None:
            self._model = SentenceTransformer(self._model_name)
        return self._model

