"""Cross-encoder reranking of a retrieval shortlist."""
from sentence_transformers import CrossEncoder

RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"   # ~90 MB, runs on CPU


class Reranker:
    def __init__(self, model_name: str = RERANK_MODEL):
        self.model = CrossEncoder(model_name)

    def rerank(self, query: str, results: list[tuple], top_k: int = 5):
        """results: [(chunk, score), ...] from the first stage. Returns [(chunk, rerank_score), ...]."""
        if not results:
            return []
        chunks = [c for c, _ in results]
        pairs = [(query, c["embed_text"]) for c in chunks]
        scores = self.model.predict(pairs)
        ranked = sorted(zip(chunks, scores), key=lambda x: x[1], reverse=True)
        return [(c, float(s)) for c, s in ranked[:top_k]]