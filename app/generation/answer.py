"""One function that turns a question into a cited answer or a refusal."""
from dataclasses import dataclass, field

from app.generation.llm import LLM, REFUSAL
from app.generation.prompt import SYSTEM_PROMPT, build_user_prompt
from app.generation.verify import CITE_RE, normalize_citations, verify


@dataclass
class Answer:
    question: str
    answer: str
    refused: bool
    zone: str
    top_score: float
    reason: str | None = None
    citations: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def _citations(answer_text: str, hits: list) -> list:
    nums = sorted({int(n) for n in CITE_RE.findall(answer_text)})
    out = []
    for n in nums:
        if 1 <= n <= len(hits):
            c, score = hits[n - 1]
            doc_label = f"{c['doc_id']} v{c['version']}"
            out.append({
                "n": n, "chunk_id": c["chunk_id"], "doc_id": c["doc_id"],
                "version": c["version"], "status": c["status"], "clause": c["clause"],
                "section": c["section"], "page": c["page"], "text": c["text"],
                "document": doc_label, "score": float(score), "snippet": c["text"],
            })
    return out


def _generate(llm: LLM, question: str, hits: list, extra: str = "") -> str:
    return normalize_citations(llm.complete(SYSTEM_PROMPT, build_user_prompt(question, hits) + extra))


def answer_question(retriever, llm: LLM, question: str, judge=None, checker=None,
                    k: int = 5, on_stage=None, filters: dict | None = None) -> Answer:
    """judge:    optional (question, hits) -> bool, 'does this evidence answer it?'
    checker:  optional (question, hits, answer) -> (bool, reason), 'is every claim supported?'
    on_stage: optional callback(str) for progress reporting (used by the streaming endpoint).
    If the checker objects, the answer is regenerated ONCE with the problem named; if the
    second attempt also fails any check, the result is a refusal (fail closed)."""
    emit = on_stage or (lambda stage: None)
    emit("retrieving evidence")
    try:
        r = retriever.retrieve(question, k=k, filters=filters)
    except TypeError:
        r = retriever.retrieve(question, k=k)

    def refuse(note: str) -> Answer:
        return Answer(question, REFUSAL, True, r.zone, r.top_score, reason=note, citations=[], notes=[note])

    if r.zone == "refuse":
        return refuse("evidence too weak")
    if r.zone == "check":
        emit("judging evidence")
        if judge is None or not judge(question, r.hits):
            return refuse("evidence uncertain and no judge confirmed it")  # fail closed

    notes = []
    emit("generating answer")
    text = _generate(llm, question, r.hits)
    emit("verifying citations")
    check = verify(text, len(r.hits))
    if not check["ok"]:
        return refuse("generated answer failed verification: " + "; ".join(check["problems"]))
    if check["refusal"]:
        return refuse("model declined to answer")

    if checker is not None:
        emit("checking claims")
        supported, reason = checker(question, r.hits, text)
        if not supported:
            emit("repairing answer")
            repair = ("\n\nYour previous answer contained a claim that its cited passage does not state: "
                      f"{reason}\nWrite the answer again. Remove that claim, or cite the passage that "
                      "really states it. Answer only what the question asks.")
            text = _generate(llm, question, r.hits, repair)
            check = verify(text, len(r.hits))
            if not check["ok"] or check["refusal"]:
                return refuse("repair attempt failed verification")
            supported, reason = checker(question, r.hits, text)
            if not supported:
                return refuse("answer not supported by its citations: " + reason)  # fail closed
            notes.append("repaired after faithfulness check")

    return Answer(question, text, False, r.zone, r.top_score, None, _citations(text, r.hits), notes)
