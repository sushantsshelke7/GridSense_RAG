import pytest

from app.generation.answer import answer_question
from app.generation.llm import FakeLLM
from app.retrieval.pipeline import KnowledgeRetriever


@pytest.fixture(scope="module")
def retriever():
    return KnowledgeRetriever()   # loads models once for all tests in this file


VERSION_TRAP_QUERIES = [
    "How long is the target time to restore supply after a feeder trip?",
    "attempt one automatic re-energisation after 3 minutes",
    "four hours for all areas",
]


@pytest.mark.parametrize("query", VERSION_TRAP_QUERIES)
def test_superseded_sop02_never_returned_as_current(retriever, query):
    result = retriever.retrieve(query, k=10)
    for chunk, _ in result.hits:
        assert chunk["status"] == "current"


def test_filter_is_what_hides_the_old_version(retriever):
    """Sanity check: without the filter the old version does appear."""
    result = retriever.retrieve("attempt one automatic re-energisation after 3 minutes",
                                k=10, status=None)
    assert any(c["status"] == "superseded" for c, _ in result.hits)


def test_unanswerable_question_is_refused(retriever):
    a = answer_question(retriever, FakeLLM(), "How often should substations be repainted?")
    assert a.refused
    assert a.citations == []


def test_answerable_question_is_answered_with_citation(retriever):
    a = answer_question(retriever, FakeLLM(),
                        "How many complaints within 20 minutes make a probable feeder outage?")
    assert not a.refused
    assert a.citations
    assert a.citations[0]["chunk_id"] == "SOP-01-v1.0-4.1"