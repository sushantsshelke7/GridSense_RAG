"""Full retrieval pipeline: hybrid -> (rewrite) -> rerank -> zone decision."""
from dataclasses import dataclass

import numpy as np

from app.retrieval.dense import DenseIndex, load_chunks
from app.retrieval.hybrid import HybridRetriever, rrf_fuse
from app.retrieval.rerank import Reranker
from app.retrieval.sparse import BM25Index

# PROVISIONAL thresholds, picked by eye from the dev questions.
# Re-fit and validate on a separate question set (see decision record 001).
ANSWER_AT_OR_ABOVE = 0.0
REFUSE_BELOW = -10.0


@dataclass
class Retrieval:
    query: str
    hits: list          # [(chunk, rerank_score), ...] best first
    top_score: float
    zone: str           # "answer" | "check" | "refuse"
    rewritten: str | None = None


class KnowledgeRetriever:
    def __init__(self, chunks_path: str = "data/chunks.jsonl", pool: int = 15, rewriter=None):
        chunks = load_chunks(chunks_path)
        self.chunks = chunks
        self.hybrid = HybridRetriever(DenseIndex(chunks), BM25Index(chunks))
        self.reranker = Reranker()
        self.pool = pool
        self.rewriter = rewriter   # optional: callable(question) -> rewritten query

    def build_hybrid(self, chunks: list[dict]) -> HybridRetriever:
        """Build a new index WITHOUT touching the live one (reuses the loaded embedding model)."""
        return HybridRetriever(DenseIndex(chunks, model=self.hybrid.dense.model), BM25Index(chunks))

    def retrieve(self, query: str, k: int = 3, status: str | None = "current",
                 filters: dict | None = None) -> Retrieval:
        hybrid = self.hybrid   # read once: a document upload may swap the index at any moment
        eff_status = filters.get("status", status) if filters else status
        shortlist = hybrid.search(query, k=self.pool, status=eff_status)
        queries, rewritten = [query], None
        if self.rewriter:
            rw = self.rewriter(query)
            if rw != query:
                rewritten = rw
                queries.append(rw)
                extra = hybrid.search(rw, k=self.pool, status=eff_status)
                shortlist = rrf_fuse([shortlist, extra], top_k=self.pool)
        chunks = [c for c, _ in shortlist]
        if filters:
            doc_id = filters.get("doc_id")
            doc_type = filters.get("doc_type")
            chunks = [
                c for c in chunks
                if (not doc_id or c["doc_id"] == doc_id)
                and (not doc_type or c["doc_type"] == doc_type)
            ]
        if not chunks:
            return Retrieval(query, [], float("-inf"), "refuse", rewritten)
        # Score against the original AND the rewrite; keep the best score per chunk.
        scores = np.max(
            [self.reranker.model.predict([(q, c["embed_text"]) for c in chunks]) for q in queries],
            axis=0,
        )
        order = np.argsort(-scores)[:k]
        hits = [(chunks[i], float(scores[i])) for i in order]
        top = hits[0][1]
        zone = ("answer" if top >= ANSWER_AT_OR_ABOVE
                else "refuse" if top < REFUSE_BELOW else "check")
        return Retrieval(query, hits, top, zone, rewritten)