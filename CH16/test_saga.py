from saga import run_saga


def make(log, fail_forward=None, fail_comp=None):
    def fwd(n):
        def f():
            if n == fail_forward:
                raise RuntimeError(n)
            log.append("do " + n)
        return f
    def cmp(n):
        def f():
            if n == fail_comp:
                raise RuntimeError("comp " + n)
            log.append("undo " + n)
        return f
    return [(n, fwd(n), cmp(n)) for n in ("预留", "派单", "通知")]


def test_all_succeed():
    log = []
    s = run_saga(make(log), {})
    assert s["status"] == "completed" and log == ["do 预留", "do 派单", "do 通知"]


def test_failure_compensates_completed_steps_in_reverse():
    log = []
    s = run_saga(make(log, fail_forward="通知"), {})
    assert s["status"] == "已补偿"
    assert log == ["do 预留", "do 派单", "undo 派单", "undo 预留"]


def test_compensation_failure_is_exposed_not_hidden():
    log = []
    s = run_saga(make(log, fail_forward="通知", fail_comp="派单"), {})
    assert s["status"] == "补偿失败" and s["stuck_at"] == "派单"
    assert "undo 预留" not in log      # 停在未解决处，由人处理


def test_resume_skips_done_steps():
    log = []
    run_saga(make(log), {"done": ["预留"]})
    assert log == ["do 派单", "do 通知"]
