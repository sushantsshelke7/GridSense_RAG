"""Cheap, deterministic checks on a generated answer."""
import re

from app.generation.llm import REFUSAL

CITE_RE = re.compile(r"\[(\d+)\]")


def verify(answer: str, n_passages: int) -> dict:
    """Checks that citations exist and point at real passages.
    It does NOT check that the cited text supports the claim; that needs
    an LLM or entailment check (faithfulness), added later."""
    if answer.strip() == REFUSAL:
        return {"ok": True, "refusal": True, "problems": []}
    problems = []
    cited = [int(x) for x in CITE_RE.findall(answer)]
    if not cited:
        problems.append("no citations")
    bad = sorted({c for c in cited if not 1 <= c <= n_passages})
    if bad:
        problems.append(f"citation to non-existent passage: {bad}")
    return {"ok": not problems, "refusal": False, "problems": problems}