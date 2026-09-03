import re

from chatbot_rag.rag.retrieval import RetrievedChunk
from chatbot_rag.rag.schemas import SourceCitation


class InvalidCitation(Exception):
    pass


def add_fallback_citation(answer: str, evidence: list[RetrievedChunk]) -> str:
    if not evidence or "[" in answer:
        return answer
    return f"{answer.rstrip()} [{evidence[0].point_id}]"


def validate_citations(point_ids: list[str], evidence: list[RetrievedChunk]) -> list[SourceCitation]:
    if evidence and not point_ids:
        raise InvalidCitation("at least one retrieved point must be cited")
    allowed = {item.point_id: item for item in evidence}
    if any(point_id not in allowed for point_id in point_ids):
        raise InvalidCitation("model cited evidence that was not retrieved")
    return [
        SourceCitation(document_id=allowed[point_id].document_id, title=allowed[point_id].title,
                       page=allowed[point_id].page, excerpt=allowed[point_id].text[:300])
        for point_id in dict.fromkeys(point_ids)
    ]


def strip_citation_markers(answer: str, point_ids: list[str]) -> str:
    cleaned = answer
    for point_id in dict.fromkeys(point_ids):
        cleaned = cleaned.replace(f"[{point_id}]", "")
    cleaned = re.sub(r"[ \t]+([.,;:!?])", r"\1", cleaned)
    cleaned = re.sub(r"[ \t]{2,}", " ", cleaned)
    cleaned = re.sub(r"[ \t]+\n", "\n", cleaned)
    return cleaned.strip()
