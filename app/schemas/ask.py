from typing import Any

from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=1000)
    filters: dict[str, Any] | None = None


class Citation(BaseModel):
    n: int
    chunk_id: str
    doc_id: str
    version: str
    status: str
    clause: str
    section: str
    page: int
    text: str
    document: str
    score: float
    snippet: str


class AskResponse(BaseModel):
    question: str
    answer: str
    refused: bool
    reason: str | None = None
    citations: list[Citation]
    zone: str
    top_score: float | None      # None when nothing was retrieved
    notes: list[str]
    index_version: str           # provenance: which index produced this
    llm: str                     # provenance: which generator produced this
