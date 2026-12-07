# 003: Known limits and deliberate trade-offs
- Streaming sends stages, then one verified answer, never unverified tokens.
- POST /documents is idempotent by (doc_id, version); a newer version supersedes older current ones.
- Ingest parser supports only the numbered-clause format; a paragraph fallback chunker is not built.
- Faithfulness check is an LLM judge and can be wrong both ways; it caused over-refusals,
  reduced by a one-shot repair loop.
- Injection defence: passages are data, tags stripped from document text, faithfulness check;
  tested for structure only, not live model behaviour.
- Free-tier Groq limits: 200k tokens per day; evaluation uses a disk cache.
