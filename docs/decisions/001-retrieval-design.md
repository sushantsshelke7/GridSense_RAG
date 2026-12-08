# 001: Retrieval, refusal, and verification design

Status: UPDATED 2026-12-08 (73 total questions: 32 dev, 27 seen held-out 1+2, 14 clean held-out 3)

## Context
The knowledge service answers engineer questions from 9 short synthetic PDFs (SOPs,
a guide, and a standard), parsed into 73 clause-level chunks. Questions are phrased
loosely ("village", "switched off", "heat-scanning device", "bucket") while the
documents use formal wording ("rural", "load shedding", "thermal survey", "category").
A confident wrong answer may be acted on in the field, so retrieval must be accurate
and refusal must be reliable. `SOP-02` exists in two versions (`v1.0` superseded,
`v2.0` current) and must never be presented as current from `v1.0`.

## Chunking and metadata
- One chunk per numbered clause (`1.1`, `2.1`, ...), wrapped lines joined.
- The `GUIDE-01` table (`Defect / Indication / Action`) is rebuilt row by row
  (4 chunks `3.T1`–`3.T4`), because raw PDF extraction returned scrambled single cells.
- Metadata per chunk: `doc_id`, `doc_title`, `doc_type`, `version`, `status`,
  `status_raw`, `effective_date`, `section`, `clause`, `page`, `source_file`.
- `embed_text` prefixes `"{doc_id} v{version} ({title}) | Section {n}: {title}\n{clause} {text}"`
  so cross-references retain context.
- Repeated headers/footers (`GridSense Distribution Co. | ...`, `Fictional training document`,
  `Page N`) are stripped.
- `SOP-02 v1.0` (6 chunks) is indexed with `status="superseded"` and filtered out by
  default (`status="current"`).

## Retrieval pipeline
1. **Dense**: `BAAI/bge-small-en-v1.5` with cosine similarity (`IndexFlatIP` on
   unit-normalized vectors; query prefix `"Represent this sentence for searching relevant passages: "`).
2. **Sparse**: `BM25Okapi` with regex `[a-z0-9]+(?:-[a-z0-9]+)*` so tokens like
   `sop-03` and `re-energisation` stay intact.
3. **Hybrid fusion**: reciprocal rank fusion (RRF, `k = 60`) over top-20 dense + BM25.
4. **LLM query rewrite + max-score rerank**: an LLM rewrites everyday wording into
   formal utility terms (`switched off` -> `load shedding`, `heat-scanning device` ->
   `thermal survey`), retrieves a second shortlist, fuses via RRF (`pool = 10`), and
   `cross-encoder/ms-marco-MiniLM-L-6-v2` scores every candidate against both the
   original query and the rewritten query, keeping `max(score_orig, score_rewrite)`.
   Top `k = 5` passages are passed to the generator (`k = 3` is also recorded for `Hit@3` / `MRR@3`).

### Dev retrieval comparison (24 dev answerable questions, pre-rewrite baseline)
| Method          | Hit@1 | Hit@3 | MRR  |
|-----------------|-------|-------|------|
| dense           | 0.83  | 0.96  | 0.90 |
| bm25            | 0.79  | 0.92  | 0.85 |
| hybrid (RRF)    | 0.92  | 0.96  | 0.94 |
| hybrid + rerank | 0.92  | 0.96  | 0.94 |

## Refusal and verification design
- **Three zones on top rerank score** (thresholds initially picked on the 32 dev questions, then `REFUSE_BELOW` softened on `train_extra`):
  - `>= 0.0`: `answer` zone
  - `< -10.0`: `refuse` zone (softened from `-9.0` after observing heavy paraphrases around `-9.6` reach the judge safely)
  - `-10.0 <= score < 0.0`: `check` zone — an LLM judge (`YES` / `NO`) decides whether the
    passages actually state the requested fact (including everyday synonyms).
- **Shortlist pool**: `pool = 15` (increased from `10` on `train_extra` so paraphrased single-clause hits such as `SOP-01-v1.0-1.2` reach the reranker).
- **Citation normalization and verification**: normalizes `[1]`, `【1】`, `[1, 2]`, and
  narrow/non-breaking spaces; requires at least one citation and rejects out-of-range
  passage numbers.
- **Faithfulness check + one-shot repair**: an LLM auditor checks `SUPPORTED` vs
  `UNSUPPORTED: <reason>` against the cited passages. If unsupported, generation runs
  once more with the reason; if still unsupported or invalid, the service fails closed
  with `"I cannot find this in the provided documents."`.
- **Fail closed**: any unclear judge/checker reply, API error, uncited reply, or
  invalid citation becomes a refusal.

## End-to-end evaluation (`scripts/22_eval_all.py`, Groq `openai/gpt-oss-120b`, reasoning `low`)
All 73 questions ran with 0 LLM errors (`134` new calls, `113` cached).

| Set                        | Type         | Answered | Cites any gold (of ans) | Cites all gold (of ans) | Refusal acc | Behaviour acc | Hit@3 | Hit@5 | MRR@3 |
|----------------------------|--------------|----------|-------------------------|-------------------------|-------------|---------------|-------|-------|-------|
| dev (24 + 8)               | Development  | 24/24    | 24/24                   | 22/24                   | 8/8 (1.00)  | 32/32 (1.000) | 1.00  | 1.00  | 0.95  |
| held-out 1 (8 + 6, seen)   | Development  | 8/8      | 8/8                     | 6/8                     | 6/6 (1.00)  | 14/14 (1.000) | 0.88  | 1.00  | 0.88  |
| held-out 2 (8 + 5, seen)   | Development  | 8/8      | 8/8                     | 8/8                     | 5/5 (1.00)  | 13/13 (1.000) | 1.00  | 1.00  | 0.88  |
| **held-out 3 (8 + 6)**     | **CLEAN**    | **4/8**  | **3/4**                 | **2/4**                 | **6/6 (1.00)** | **10/14 (0.714)** | **0.62** | **0.75** | **0.50** |

Overall across all 73 pre-tuning questions: `69/73 = 0.945`, `25/25 = 100%` refusal accuracy on
unanswerable questions (zero false positives), `0` refusals triggered by the final
faithfulness check after repair.

### Post-tuning evaluation on `train_extra` (`15` answerable + `5` unanswerable)
After freezing `held-out 3`, we added `train_extra_questions.json` (15+5) and `heldout4_questions.json` (12+8):
- **Baseline on `train_extra`**: `13/15` answered (`12/13` cites gold), `5/5` refused, `0.900` behaviour accuracy, `Hit@3 = 0.87`, `Hit@5 = 0.87`, `MRR@3 = 0.77`.
- **After tuning on `train_extra` (`pool=15`, `REFUSE_BELOW=-10.0`, expanded `REWRITE_SYSTEM` & `JUDGE_SYSTEM`)**: `15/15` answered (`15/15` cites gold, `12/15` cites all gold), `5/5` refused, **`1.000` behaviour accuracy**, `Hit@3 = 0.93`, `Hit@5 = 1.00`, `MRR@3 = 0.79` (`0` failures).
- **`held-out 4 (CLEAN, 12+8)`**: Chunk IDs validated (`scripts/15_check_heldout.py`); clean run aborted mid-execution by `GroqLLM` fail-fast at Groq's 200k TPD daily limit (`537` completions cached in `data/cache/llm_cache.jsonl`). Resume with `ONLY="held-out 4" python scripts/22_eval_all.py` once quota resets.

## Clean-set (`held-out 3`) failure analysis
Prompts, thresholds, and questions were NOT changed after running `held-out 3`.
1. **Retrieval misses (2 answerable questions)**:
   - *"After checking a meter suspected of stealing power, what are the exact four results we can log in the system?"* (`SOP-04-v1.0-5.1`): gold not in top 5; another SOP-04 chunk scored `1.22` (answer zone) and the generator declined (`model declined to answer`).
   - *"Before trying to turn power back on after a breaker drops out, what do we need to verify first under the current rules?"* (`SOP-02-v2.0-2.2`): answered using `SOP-02-v2.0-3.1` (`1.08`), citing no gold chunk (`SOP-02-v2.0-2.2` not in top 5).
2. **Threshold / Judge / Generation over-refusals (3 answerable questions where gold was in top 3)**:
   - *"What happens to a call-in fault ticket if the desk agent cannot figure out which bucket to put it into?"* (`SOP-01-v1.0-3.2`): gold retrieved at rank 2, but cross-encoder scored `-9.65 < -9.0` (refuse zone) due to informal wording (`"bucket"` vs `"category"`), refusing before generation.
   - *"How quickly do we have to send a receipt message to someone who reports a fault, and when are we allowed to tell them when the power will be back?"* (`SOP-01-v1.0-6.1`, `6.2`): gold at rank 1, score `-0.39` (`check` zone); judge returned `NO`.
   - *"When we see weeping fluid around a transformer porcelain insulator or notice the breather crystals have turned pink, what repairs are needed?"* (`GUIDE-01-v1.0-3.T2`, `3.T4`): gold at rank 1, score `-8.44` (`check` zone); judge returned `NO`.

## Consequences and known limits
- Development sets (`dev`, `held-out 1`, `held-out 2`) show `1.000` behaviour accuracy
  partly because query-rewrite examples and thresholds (`0` / `-9`) were shaped after
  seeing them; the clean `held-out 3` result (`0.714` behaviour accuracy, `1.00` refusal
  accuracy, `0.62` Hit@3, `0.75` Hit@5) is the honest generalization indicator.
- Each set has only 13–32 questions (1 question on `held-out 3` is ~7 percentage points),
  and the corpus consists of 9 synthetic one-page PDFs.
- Version handling and prompt-injection structure are verified offline in `tests/test_pipeline.py`
  and `tests/test_injection.py`.
