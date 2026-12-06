"""Dense (embedding) retrieval over the clause chunks."""
import json
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

MODEL_NAME = "BAAI/bge-small-en-v1.5"
QUERY_PREFIX = "Represent this sentence for searching relevant passages: "


def load_chunks(path: str | Path) -> list[dict]:
    text = Path(path).read_text(encoding="utf-8")
    return [json.loads(line) for line in text.splitlines() if line.strip()]


class DenseIndex:
    def __init__(self, chunks: list[dict], model: SentenceTransformer | None = None):
        self.chunks = chunks
        self.model = model or SentenceTransformer(MODEL_NAME)
        # Documents are embedded WITHOUT the query prefix.
        vecs = self.model.encode(
            [c["embed_text"] for c in chunks],
            normalize_embeddings=True,   # unit length -> dot product == cosine
            convert_to_numpy=True,
        ).astype("float32")
        self.index = faiss.IndexFlatIP(vecs.shape[1])   # exact inner-product search
        self.index.add(vecs)

    def search(self, query: str, k: int = 5, status: str | None = "current"):
        """Return [(chunk, cosine_score), ...]. status=None searches every version."""
        q = self.model.encode(
            [QUERY_PREFIX + query], normalize_embeddings=True, convert_to_numpy=True
        ).astype("float32")
        # The corpus is tiny, so rank everything and filter afterwards.
        scores, idx = self.index.search(q, len(self.chunks))
        results = []
        for score, i in zip(scores[0], idx[0]):
            chunk = self.chunks[i]
            if status and chunk["status"] != status:
                continue
            results.append((chunk, float(score)))
            if len(results) == k:
                break
        return results