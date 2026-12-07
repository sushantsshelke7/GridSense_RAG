from app.generation.llm import CachedLLM


class Counter:
    model = "stub"

    def __init__(self):
        self.calls = 0

    def complete(self, system, user):
        self.calls += 1
        return f"reply {self.calls}"


def test_second_identical_call_is_served_from_cache(tmp_path):
    inner = Counter()
    llm = CachedLLM(inner, path=tmp_path / "c.jsonl")
    assert llm.complete("s", "u") == llm.complete("s", "u")
    assert inner.calls == 1 and llm.hits == 1


def test_cache_survives_a_restart(tmp_path):
    p = tmp_path / "c.jsonl"
    CachedLLM(Counter(), path=p).complete("s", "u")
    inner = Counter()
    assert CachedLLM(inner, path=p).complete("s", "u") == "reply 1"
    assert inner.calls == 0


def test_different_prompt_is_a_miss(tmp_path):
    inner = Counter()
    llm = CachedLLM(inner, path=tmp_path / "c.jsonl")
    llm.complete("s", "u1")
    llm.complete("s", "u2")
    assert inner.calls == 2