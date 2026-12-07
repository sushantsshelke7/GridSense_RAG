from types import SimpleNamespace

from app.generation.answer import answer_question

CHUNK = {"chunk_id": "SOP-06-v1.0-2.1", "doc_id": "SOP-06", "version": "1.0", "status": "current",
         "clause": "2.1", "section": "2. Notice", "page": 1,
         "text": "Affected consumers must be notified at least 48 hours in advance."}


class Retriever:
    def retrieve(self, question, k=5):
        return SimpleNamespace(zone="answer", hits=[(CHUNK, 1.0)], top_score=1.0)


class SeqLLM:
    def __init__(self, replies):
        self.replies, self.calls = list(replies), 0

    def complete(self, system, user):
        self.calls += 1
        return self.replies.pop(0)


def seq_checker(results):
    it = iter(results)
    return lambda q, h, a: next(it)


def test_supported_first_time_makes_one_call():
    llm = SeqLLM(["48 hours [1]"])
    a = answer_question(Retriever(), llm, "q", checker=seq_checker([(True, "")]))
    assert not a.refused and llm.calls == 1 and a.notes == []


def test_repair_succeeds_on_second_attempt():
    llm = SeqLLM(["48 hours and 7 days [1]", "48 hours [1]"])
    a = answer_question(Retriever(), llm, "q", checker=seq_checker([(False, "7 days"), (True, "")]))
    assert not a.refused and llm.calls == 2
    assert "repaired after faithfulness check" in a.notes


def test_still_unsupported_after_repair_refuses():
    llm = SeqLLM(["bad [1]", "still bad [1]"])
    a = answer_question(Retriever(), llm, "q", checker=seq_checker([(False, "a"), (False, "b")]))
    assert a.refused and a.citations == []