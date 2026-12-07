from app.generation.judge import make_judge

HITS = [({"doc_id": "SOP-04", "version": "1.0", "clause": "3.2", "page": 1,
          "status": "current", "text": "A meter with very low use may be vacant."}, -1.0)]


class Stub:
    def __init__(self, reply=None, error=None):
        self.reply, self.error = reply, error

    def complete(self, system, user):
        if self.error:
            raise self.error
        return self.reply


def test_yes_is_accepted():
    assert make_judge(Stub("YES"))("q", HITS)
    assert make_judge(Stub("yes."))("q", HITS)


def test_no_is_rejected():
    assert not make_judge(Stub("NO"))("q", HITS)


def test_anything_unclear_fails_closed():
    assert not make_judge(Stub("Probably, but I am not sure"))("q", HITS)
    assert not make_judge(Stub(""))("q", HITS)


def test_api_error_fails_closed():
    assert not make_judge(Stub(error=RuntimeError("boom")))("q", HITS)