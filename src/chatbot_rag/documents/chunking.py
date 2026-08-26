import re
from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class SourceBlock:
    text: str
    page: int | None


@dataclass(frozen=True)
class Chunk:
    index: int
    text: str
    page: int | None


def normalize_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def chunk_blocks(
    blocks: list[SourceBlock],
    *,
    tokenizer: Callable[[str], list[str]],
    target_tokens: int = 700,
    overlap_tokens: int = 100,
) -> list[Chunk]:
    if target_tokens <= 0 or overlap_tokens < 0 or overlap_tokens >= target_tokens:
        raise ValueError("chunk sizes must satisfy 0 <= overlap < target")
    chunks: list[Chunk] = []
    step = target_tokens - overlap_tokens
    for block in blocks:
        text = normalize_text(block.text)
        if not text:
            continue
        tokens = tokenizer(text)
        for start in range(0, len(tokens), step):
            window = tokens[start : start + target_tokens]
            if not window:
                break
            chunks.append(Chunk(index=len(chunks), text=" ".join(window), page=block.page))
            if start + target_tokens >= len(tokens):
                break
    return chunks

