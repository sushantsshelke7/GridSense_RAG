from app.generation.llm import REFUSAL
from app.generation.verify import normalize_citations, verify


def test_fullwidth_brackets_are_normalised():
    assert normalize_citations("up to 6 hours【1】, target 5 hours【2】.") == "up to 6 hours[1], target 5 hours[2]."


def test_grouped_citations_are_split():
    assert normalize_citations("both apply [1, 2]") == "both apply [1][2]"


def test_odd_spaces_are_replaced():
    assert "\u202f" not in normalize_citations("6\u202fhours [1]")


def test_valid_citation_passes():
    assert verify("Shed industrial load first. [1]", 3)["ok"]


def test_missing_citation_fails():
    assert "no citations" in verify("Shed industrial load first.", 3)["problems"]


def test_citation_to_nonexistent_passage_fails():
    assert not verify("Something. [5]", 3)["ok"]


def test_refusal_is_ok():
    assert verify(REFUSAL, 0)["refusal"]