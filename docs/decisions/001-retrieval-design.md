# 001: Retrieval design

Status: DRAFT (provisional, based on a 24-question test set)

## Context
The knowledge service answers engineer questions from 9 short PDF documents
(73 clause-level chunks). Questions are phrased loosely ("village", "switched
off", "live wire") while the documents use formal wording ("rural", "load
shedding", "conductor"). A confident wrong answer may be acted on in the field,
so retrieval must be accurate and refusal must be reliable.

## Options considered
1. Dense retrieval only (BAAI/bge-small-en-v1.5 embeddings, cosine similarity)
2. BM25 keyword retrieval only
3. Hybrid: dense + BM25 fused with reciprocal rank fusion (RRF, k = 60)
4. Hybrid + cross-encoder reranker (ms-marco-MiniLM-L-6-v2)

## What we measured
24 questions (15 written with the source chunk in view, 9 written to be harder),
gold = the chunk(s) containing the answer.

| Method          | Hit@1 | Hit@3 | MRR  |
|-----------------|-------|-------|------|
| dense           | 0.83  | 0.96  | 0.90 |
| bm25            | 0.79  | 0.92  | 0.85 |
| hybrid (RRF)    | 0.92  | 0.96  | 0.94 |
| hybrid+rerank   | 0.92  | 0.96  | 0.94 |

On the first 15 (easier) questions dense and hybrid both scored 1.00, so that
set could not separate the methods. Differences on the harder set are 1-2
questions, so they are weak evidence.

## Decision
Use hybrid retrieval (dense + BM25 + RRF). The two retrievers failed on
different questions (BM25 misses paraphrases; dense misses exact identifiers
like "SOP-03"), and fusion by rank avoids mixing incomparable score scales.
Reranking did not improve ranking on this set (it fixed one question and broke
another), so it is kept only as a possible relevance signal for refusal, not as
a proven ranking improvement. TODO: confirm after the test set grows to 40+.

## Consequences and known failures
- Vocabulary-gap failure: "Who gets switched off last when demand is too high?"
  (gold: SOP-05 3.1 and 3.2) is not found in the top 10 even with hybrid and
  reranking; with a pool of 20 it appears at rank 16-19. Neither retriever links
  "switched off" to "shed". Possible fix: LLM query rewriting. TODO: test.
- Near-miss unanswerable questions ("What is the penalty for meter tampering?")
  get high scores because the topic is covered even though the fact is not.
  Reranker scores separate answerable from unanswerable much better than raw
  cosine, but the tails still overlap, so a score threshold alone cannot decide
  refusals. TODO: design the three-zone refusal rule and test it on a held-out
  set.
- Test set is small and was written by the same person who built the system.
  TODO: expand to 40+ questions, including version-trap and multi-chunk cases.
- Superseded documents (SOP-02 v1.0) are filtered out by default via the
  status field. TODO: add a test proving v1.0 never appears as a current answer.