from pydantic import BaseModel


class DocumentOut(BaseModel):
    doc_id: str
    title: str
    version: str
    status: str
    effective_date: str
    effective: str
    source_file: str
    chunks: int


class DocumentListOut(BaseModel):
    items: list[DocumentOut]


class IngestOut(BaseModel):
    doc_id: str
    version: str
    status: str
    chunks: int
    replaced: bool
    superseded_versions: list[str]
