"""Full retrieval pipeline: hybrid -> rerank -> zone decision."""
from dataclasses import dataclass

from app.retrieval.dense import DenseIndex, load_chunks
from app.retrieval.hybrid import HybridRetriever
from app.retrieval.rerank import Reranker
from app.retrieval.sparse import BM25Index

# PROVISIONAL thresholds, picked by eye from the 24 + 8 dev questions.
# They are fit on the same data we would test on, so re-fit and validate
# on a separate question set before trusting them (see decision record 001).
ANSWER_AT_OR_ABOVE = 0.0
REFUSE_BELOW = -9.0


@dataclass
class Retrieval:
    query: str
    hits: list          # [(chunk, rerank_score), ...] best first
    top_score: float
    zone: str           # "answer" | "check" | "refuse"


class KnowledgeRetriever:
    def __init__(self, chunks_path: str = "data/chunks.jsonl", pool: int = 10):
        chunks = load_chunks(chunks_path)
        self.hybrid = HybridRetriever(DenseIndex(chunks), BM25Index(chunks))
        self.reranker = Reranker()
        self.pool = pool

    def retrieve(self, query: str, k: int = 3, status: str | None = "current") -> Retrieval:
        shortlist = self.hybrid.search(query, k=self.pool, status=status)
        hits = self.reranker.rerank(query, shortlist, top_k=k)
        if not hits:
            return Retrieval(query, [], float("-inf"), "refuse")
        top = hits[0][1]
        if top >= ANSWER_AT_OR_ABOVE:
            zone = "answer"
        elif top < REFUSE_BELOW:
            zone = "refuse"
        else:
            zone = "check"
        return Retrieval(query, hits, top, zone)