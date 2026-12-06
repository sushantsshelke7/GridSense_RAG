"""Keyword (BM25) retrieval over the clause chunks."""
import re

import numpy as np
from rank_bm25 import BM25Okapi

# Keeps "sop-03" and "re-energisation" as single tokens, so identifiers match exactly.
TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")


def tokenize(text: str) -> list[str]:
    return TOKEN_RE.findall(text.lower())


class BM25Index:
    def __init__(self, chunks: list[dict]):
        self.chunks = chunks
        self.bm25 = BM25Okapi([tokenize(c["embed_text"]) for c in chunks])

    def search(self, query: str, k: int = 5, status: str | None = "current"):
        scores = self.bm25.get_scores(tokenize(query))
        results = []
        for i in np.argsort(-scores):
            chunk = self.chunks[i]
            if scores[i] <= 0:          # no query word matched at all
                break
            if status and chunk["status"] != status:
                continue
            results.append((chunk, float(scores[i])))
            if len(results) == k:
                break
        return results