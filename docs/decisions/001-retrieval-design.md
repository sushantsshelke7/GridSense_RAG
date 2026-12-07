# 001: Retrieval and refusal design

Status: UPDATED 2026-12-07 (dev set 24 + 8 questions, held-out set 8 + 6)

## Context
The knowledge service answers engineer questions from 9 short PDFs (SOPs, a
guide and a standard), parsed into 73 clause-level chunks. Questions are phrased
loosely ("village", "switched off", "heat-scanning device") while the documents
use formal wording ("rural", "load shedding", "thermal survey"). A confident
wrong answer may be acted on in the field, so retrieval must be accurate and
refusal must be reliable. SOP-02 exists in two versions (v1.0 superseded, v2.0
current) and must never be presented as current from the old version.

## Chunking and metadata
- One chunk per numbered clause. The documents are one page of self-contained
  rules, so fixed-size chunks would split or merge clauses.
- The GUIDE-01 table is rebuilt row by row (one chunk per defect), because the
  PDF extractor returned it as scrambled single cells.
- Each chunk carries doc, version, status, effective date, section, clause, page.
- embed_text adds a context prefix (document, version, section title) so that
  clauses such as "These internal targets are stricter..." keep their meaning.
- Headers and footers are stripped so they do not make unrelated chunks similar.
- SOP-02 v1.0 is indexed but marked superseded and filtered out by default.

## Options considered
1. Dense only (BAAI/bge-small-en-v1.5, cosine similarity, FAISS)
2. BM25 only (keyword)
3. Hybrid: dense + BM25 fused with reciprocal rank fusion (RRF, k = 60)
4. Hybrid + cross-encoder reranker (ms-marco-MiniLM-L-6-v2)

## What we measured (retrieval, 24 dev questions)
| Method          | Hit@1 | Hit@3 | MRR  |
|-----------------|-------|-------|------|
| dense           | 0.83  | 0.96  | 0.90 |
| bm25            | 0.79  | 0.92  | 0.85 |
| hybrid (RRF)    | 0.92  | 0.96  | 0.94 |
| hybrid + rerank | 0.92  | 0.96  | 0.94 |

The first 15 questions were written with the answer chunks in view and were too
easy (dense and hybrid both scored 1.00), so 9 harder ones were added. On the
final set the differences are 1 to 2 questions, so they are weak evidence.

## Decision: retrieval
Use hybrid retrieval (dense + BM25 + RRF). Dense fails on exact identifiers
("SOP-03"), BM25 fails on paraphrases ("empty house"); they failed on different
questions, and fusing by rank avoids mixing incomparable score scales.
The reranker was neutral for ranking (it fixed one question and broke another),
so it is kept as a relevance signal for refusal, not as a proven ranking gain.

## Refusal design
- Raw cosine scores cannot decide refusals: answerable and unanswerable
  questions overlapped heavily.
- Reranker scores separate them much better (top-1 median +7.24 for answerable,
  -8.56 for unanswerable) but the tails still overlap (a near-miss such as
  "penalty for meter tampering" scored -0.56).
- Three zones on the top reranker score: >= 0 answer; < -9 refuse; in between
  ask an LLM judge "do these passages state the fact asked for?" (YES or NO).
- Fail closed: any unclear judge reply, API error, uncited answer or citation to
  a non-existent passage becomes a refusal.
- Thresholds (0 and -9) were picked by eye on the 32 dev questions, so dev
  numbers are optimistic.

## End-to-end results
| Set                | Answerable answered | Unanswerable refused | Behaviour accuracy |
|--------------------|---------------------|----------------------|--------------------|
| Dev, no judge      | 20/24               | 8/8                  | 28/32 = 0.875      |
| Dev, with judge    | 23/24               | 8/8                  | 31/32 = 0.969      |
| Held-out (8 + 6)   | 6/8                 | 6/6                  | 12/14 = 0.857      |

On the held-out set, answered questions cited at least one gold chunk 6/6 times
and all gold chunks 4/6 times. Held-out has only 14 questions: one question is
about 7 points, so treat it as an indication, not a measurement. That set has
now been seen and is used up.

## Failure analysis
- Both wrongly refused held-out questions were RETRIEVAL failures:
  "heat-scanning device" (gold: "thermal survey", GUIDE-01 2.1) and a 3-part
  broken-wire question whose gold chunks SOP-03 1.1 and 4.1 were not in the
  top 3. The judge correctly said NO to incomplete evidence.
- Dev failure "Who gets switched off last when demand is too high?" (gold:
  SOP-05 3.1, 3.2) is the same type: a vocabulary gap ("switched off" vs
  "shed"). Widening the reranker pool to 20 only moved the gold chunk to rank
  16 to 19.
- 4 of 6 held-out unanswerable questions reached the answer zone (scores 0.35
  to 3.64); the LLM itself declined them ("model declined to answer"). So the
  generation prompt carries part of the refusal, and a score threshold alone
  cannot catch near-misses.
- The held-out answerable set has no STD-01 or SOP-04 questions and leans on
  easy matches, which limits what it can show.

## Consequences and known limits
- Test sets are small and written by the person who built the system. The
  corpus is 9 one-page synthetic documents; results do not transfer to a real
  document set.
- The verifier checks that citations exist and point at real passages. It does
  not yet check that the cited text supports the claim (faithfulness).
- Version handling: tests prove SOP-02 v1.0 never appears as current, and that
  it does appear when the status filter is off (tests/test_pipeline.py).
- Retrieved text is treated as data in the prompt. Dedicated prompt-injection
  tests are still to do.

## Next steps
- TODO: query rewriting (LLM maps "heat-scanning device" to "thermal survey"),
  measured on the dev set; then write a fresh held-out set for a clean number.
- TODO: expand to 40+ questions in one harness (the brief's minimum), covering
  STD-01, SOP-04 and version-trap cases.
- TODO: validate the thresholds on questions not used to choose them.
- TODO: faithfulness check and prompt-injection tests.