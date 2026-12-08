from pydantic import BaseModel


class HealthOut(BaseModel):
    status: str


class ReadyOut(BaseModel):
    status: str


class ThresholdsOut(BaseModel):
    answer_at_or_above: float
    refuse_below: float


class ModelInfoOut(BaseModel):
    index_version: str
    chunks: int
    embedding_model: str
    reranker_model: str
    llm: str
    thresholds: ThresholdsOut
