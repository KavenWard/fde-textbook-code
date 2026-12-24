from retry import call_with_retry, backoff


class Boom(Exception):
    def __init__(self, kind):
        self.kind = kind


def classify(e):
    return e.kind


def flaky(fails, kind="transient"):
    calls = {"n": 0}
    def fn():
        calls["n"] += 1
        if calls["n"] <= fails:
            raise Boom(kind)
        return "ok"
    return fn, calls


def test_retries_transient_then_succeeds():
    fn, calls = flaky(2)
    r = call_with_retry(fn, classify, sleep=lambda s: None)
    assert r["status"] == "ok" and calls["n"] == 3


def test_attempt_limit_gives_exhausted():
    fn, calls = flaky(99)
    r = call_with_retry(fn, classify, max_attempts=4, sleep=lambda s: None)
    assert r["status"] == "exhausted" and calls["n"] == 4


def test_permanent_and_unknown_not_retried():
    for kind in ("permanent", "unknown"):
        fn, calls = flaky(99, kind)
        r = call_with_retry(fn, classify, sleep=lambda s: None)
        assert r["status"] == kind and calls["n"] == 1


def test_total_deadline_stops_retries():
    fn, calls = flaky(99)
    t = {"v": 0.0}
    r = call_with_retry(fn, classify, max_attempts=50, deadline=5.0,
                        sleep=lambda s: t.__setitem__("v", t["v"] + s),
                        now=lambda: t["v"])
    assert r["status"] == "exhausted" and calls["n"] < 50


def test_backoff_is_capped():
    assert all(backoff(n, 1.0, 30.0) <= 30.0 for n in range(20))
