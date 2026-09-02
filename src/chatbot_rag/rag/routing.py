import unicodedata
from enum import StrEnum


class RagRoute(StrEnum):
    FAST = "fast-rag"
    DEEP = "deep-rag"


def _normalized(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.casefold())
    return "".join(character for character in decomposed if not unicodedata.combining(character))


def classify_rag_route(question: str) -> RagRoute:
    text = _normalized(question)
    broad_markers = (
        "resumo completo",
        "visao geral",
        "panorama",
        "toda a historia",
        "historia completa",
        "explique tudo",
        "complete summary",
        "overview",
        "entire history",
    )
    topic_markers = (
        "politic", "sociedad", "econom", "guerra", "relig", "filosof", "arte",
        "minoic", "micenic", "atenas", "esparta", "macedon", "helenistic",
    )
    topic_count = sum(marker in text for marker in topic_markers)
    if any(marker in text for marker in broad_markers) or topic_count >= 4:
        return RagRoute.DEEP
    return RagRoute.FAST
