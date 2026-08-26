from pydantic import BaseModel


class SourceCitation(BaseModel):
    document_id: str
    title: str
    page: int | None
    excerpt: str


class GroundedAnswer(BaseModel):
    answer: str
    cited_point_ids: list[str]

