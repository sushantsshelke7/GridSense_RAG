from app.generation.faithfulness import make_checker

HITS = [({"doc_id": "STD-01", "version": "1.0", "clause": "4.1", "page": 1,
          "status": "current", "text": "Consumers must be given at least 48 hours notice."}, 1.0)]


class Stub:
    def __init__(self, reply=None, error=None):
        self.reply, self.error = reply, error

    def complete(self, system, user):
        if self.error:
            raise self.error
        return self.reply


def test_supported_passes():
    ok, reason = make_checker(Stub("SUPPORTED"))("q", HITS, "48 hours [1]")
    assert ok and reason == ""


def test_unsupported_fails_with_reason():
    ok, reason = make_checker(Stub("UNSUPPORTED: hospitals get 48 hours"))("q", HITS, "x [1]")
    assert not ok and "hospitals" in reason


def test_unsupported_is_not_mistaken_for_supported():
    ok, _ = make_checker(Stub("unsupported"))("q", HITS, "x [1]")
    assert not ok


def test_unclear_reply_fails_closed():
    assert not make_checker(Stub("Looks fine to me"))("q", HITS, "x [1]")[0]


def test_api_error_fails_closed():
    assert not make_checker(Stub(error=RuntimeError("boom")))("q", HITS, "x [1]")[0]