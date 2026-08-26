from typing import Protocol

from pydantic import BaseModel, Field


class GenerationRequest(BaseModel):
    system: str
    evidence: list[str]
    question: str
    temperature: float = Field(default=0.1, ge=0, le=2)


class LLMProvider(Protocol):
    @property
    def name(self) -> str: ...

    @property
    def model_name(self) -> str: ...

    async def generate(self, request: GenerationRequest) -> str: ...


class EmbeddingProvider(Protocol):
    @property
    def dimension(self) -> int: ...

    @property
    def model_name(self) -> str: ...

    async def embed_documents(self, texts: list[str]) -> list[list[float]]: ...

    async def embed_query(self, text: str) -> list[float]: ...


class ProviderUnavailable(Exception):
    pass

