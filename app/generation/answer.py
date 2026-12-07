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
    citations: list = field(default_factory=list)
    notes: list = field(default_factory=list)


def _citations(answer_text: str, hits: list) -> list:
    nums = sorted({int(n) for n in CITE_RE.findall(answer_text)})
    out = []
    for n in nums:
        if 1 <= n <= len(hits):
            c = hits[n - 1][0]
            out.append({
                "n": n, "chunk_id": c["chunk_id"], "doc_id": c["doc_id"],
                "version": c["version"], "status": c["status"], "clause": c["clause"],
                "section": c["section"], "page": c["page"], "text": c["text"],
            })
    return out


def answer_question(retriever, llm: LLM, question: str, judge=None) -> Answer:
    """judge: optional callable (question, hits) -> bool, 'does this evidence answer it?'"""
    r = retriever.retrieve(question)

    def refuse(note: str) -> Answer:
        return Answer(question, REFUSAL, True, r.zone, r.top_score, [], [note])

    if r.zone == "refuse":
        return refuse("evidence too weak")
    if r.zone == "check" and (judge is None or not judge(question, r.hits)):
        return refuse("evidence uncertain and no judge confirmed it")  # fail closed

    text = normalize_citations(llm.complete(SYSTEM_PROMPT, build_user_prompt(question, r.hits)))
    check = verify(text, len(r.hits))
    if not check["ok"]:
        return refuse("generated answer failed verification: " + "; ".join(check["problems"]))
    if check["refusal"]:
        return refuse("model declined to answer")
    return Answer(question, text, False, r.zone, r.top_score, _citations(text, r.hits), [])