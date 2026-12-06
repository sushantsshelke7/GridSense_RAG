"""Hybrid retrieval: dense + BM25, fused with reciprocal rank fusion (RRF)."""
from collections import defaultdict


def rrf_fuse(rankings: list[list[tuple]], k: int = 60, top_k: int = 5):
    """rankings: ranked lists of (chunk, score), best first. Scores are ignored; only ranks count."""
    fused = defaultdict(float)
    by_id = {}
    for ranking in rankings:
        for rank, (chunk, _score) in enumerate(ranking, start=1):
            cid = chunk["chunk_id"]
            fused[cid] += 1.0 / (k + rank)
            by_id[cid] = chunk
    ordered = sorted(fused, key=fused.get, reverse=True)[:top_k]
    return [(by_id[cid], fused[cid]) for cid in ordered]


class HybridRetriever:
    def __init__(self, dense, sparse, pool: int = 20):
        self.dense, self.sparse, self.pool = dense, sparse, pool

    def search(self, query: str, k: int = 5, status: str | None = "current"):
        d = self.dense.search(query, k=self.pool, status=status)
        s = self.sparse.search(query, k=self.pool, status=status)
        return rrf_fuse([d, s], top_k=k)