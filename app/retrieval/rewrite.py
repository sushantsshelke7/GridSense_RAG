"""LLM query rewriting: map everyday wording to the documents' formal wording."""
import logging

from app.generation.llm import LLM, REFUSAL

log = logging.getLogger("knowledge")

REWRITE_SYSTEM = """You rewrite questions from power-utility field engineers into a short search query.
Use the formal vocabulary of utility procedures. Examples of mappings:
- switched off / cut power to areas -> load shedding
- heat-scanning device / heat camera -> thermal survey, thermal scan
- village / countryside -> rural area
- stealing power / theft -> tampering, bypass
- turn back on / put back on / restart -> re-energise, re-energisation
- demand too high / overloaded -> transformer loading, overload
- tripped line -> feeder trip
- ways to reach us / how to report -> complaint channels
- bucket / group -> category, classify
- receipt message / confirm receipt -> acknowledgement
- breather crystals -> silica gel saturated
- weeping fluid / insulator -> oil seepage, bushing
Keep every number, document code and key fact from the question.
Output ONLY the rewritten query on one line. Do not answer the question."""


def make_rewriter(llm: LLM):
    def rewrite(question: str) -> str:
        try:
            out = llm.complete(REWRITE_SYSTEM, question).strip().splitlines()
        except Exception:
            log.exception("rewrite failed; using the original question")
            return question
        text = out[0].strip() if out else ""
        if 3 <= len(text) <= 300 and text != REFUSAL:
            return text
        return question
    return rewrite
