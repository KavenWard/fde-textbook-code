import pytest

from fanout import run_subtasks
from repeat_stats import pass_hat_k, wilson, zero_event_upper
from retry import call_with_retry
from saga import run_saga
from state_machine import apply_event
from test_state_machine import make


def test_missing_flow_is_an_error():
    with pytest.raises(LookupError):
        apply_event(make(), "F9", "校验通过")


def test_retry_rejects_bad_limits():
    with pytest.raises(ValueError):
        call_with_retry(lambda: 1, str, max_attempts=0)


def test_empty_fanout():
    assert run_subtasks([], {}, {}, 100)["complete"]


def test_resume_after_compensation_does_not_run_forward_again():
    log = []
    steps = [("甲", lambda: log.append("做"), lambda: None)]
    for status in ("completed", "已补偿"):
        run_saga(steps, {"status": status})
    assert log == []


def test_repeat_statistics():
    assert pass_hat_k(3, 2, 2) == pytest.approx(1 / 3)
    lo, hi = wilson(27, 30)
    assert lo < 0.9 < hi
    assert zero_event_upper(30) == pytest.approx(0.095, abs=0.001)
