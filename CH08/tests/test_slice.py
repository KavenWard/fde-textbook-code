# tests/test_slice.py：表8-3每类失败的注入测试与响应不变量
import json
import pytest

from hezhong_ops.models.channels import Scripted
from hezhong_ops.rules import core
from hezhong_ops.service import pipeline
from hezhong_ops.service.fetch import ReadError, RecordSource
from hezhong_ops.service.response import Handoff, Verdict

TID = "TT-2026000517"
NOW = "2026-03-02 08:00"


def records(desc="基带板卡故障，需更换", line="已到库", rv="已预留给其他工单", sla=True):
    recs = {TID: {"type": "ticket", "desc": desc, "opened_at": "2026-03-02 07:00"}}
    if line:
        recs["TP-1"] = {"type": "ticket_part", "part_id": "P-30218", "state": line}
    if rv:
        recs["RV-1"] = {"type": "reservation", "part_id": "P-30218", "state": rv}
    if sla:
        recs["K-1"] = {"type": "contract", "response_minutes": 120}
    return recs


def check(recs, **kw):
    return pipeline.check_ticket(TID, RecordSource(recs), NOW, **kw)


def test_records_conflict_tt517():
    v, _ = check(records())
    assert (v.action, v.handoff.reason) == ("handoff", "records_conflict")
    assert {"TP-1", "RV-1"} <= set(v.basis)


class Flaky:
    def __init__(self, failures, recs):
        self.failures, self.calls, self.inner = failures, 0, RecordSource(recs)

    def read(self, ticket_id):
        self.calls += 1
        if self.calls <= self.failures:
            raise ReadError("读取超时")
        return self.inner.read(ticket_id)


def test_read_failure_retries_once_then_hands_off():
    src = Flaky(2, records())
    v, _ = pipeline.check_ticket(TID, src, NOW)
    assert src.calls == 2 and v.handoff.reason == "read_failed" and v.seen == ()


def test_read_failure_recovers_on_retry():
    src = Flaky(1, records(line="未到库", rv="缺货，待采购到库"))
    v, _ = pipeline.check_ticket(TID, src, NOW)
    assert v.action == "flag"


@pytest.mark.parametrize("recs, kw, reason", [
    (records(line="下落不明"), {}, "field_invalid"),
    (records(line="未到库", rv="缺货，待采购到库", sla=False), {}, "no_contract"),
    (records(line="未到库", rv="缺货，待采购到库"),
     {"params": core.load_params(clock_start=None)}, "deadline_param"),
    (records(line=None, rv=None), {}, "swap_without_parts"),
])
def test_rule_side_failures(recs, kw, reason):
    v, _ = check(recs, **kw)
    assert (v.action, v.handoff.reason) == ("handoff", reason)
    assert v.handoff.next_step


def test_part_status_diverge_keeps_other_reasons():
    recs = records(line="未到库", rv=None, sla=False)
    recs["TP-2"] = {"type": "ticket_part", "part_id": "P-30218", "state": "已领出"}
    v, _ = check(recs)
    assert v.handoff.reason == "no_contract"                  # 优先级在前者为主要原因
    assert "part_status_diverge" in v.handoff.preliminary    # 其余原因保留


def test_model_failure_keeps_rule_results():
    v, t = check(records(line="未到库", rv="缺货，待采购到库"),
                 params=core.load_params(model_enabled=True), model=Scripted("{坏的"))
    assert v.handoff.reason == "model_failed" and "在等备件：是" in v.handoff.preliminary
    assert t["model_record"].handed_off


def test_model_cannot_cancel_rule_handoff():
    ok = json.dumps({"evidence": "需更换", "verdict": "requires_swap", "need_human": False},
                    ensure_ascii=False)
    v, _ = check(records(), params=core.load_params(model_enabled=True), model=Scripted(ok))
    assert v.handoff.reason == "records_conflict"


def test_unexpected_error_becomes_rule_error(monkeypatch):
    def boom(rows):
        raise KeyError("x")
    monkeypatch.setattr(core, "is_waiting", boom)
    v, t = check(records())
    assert v.handoff.reason == "rule_error" and "KeyError" in t["error"]


def test_model_switch_off_returns_to_rules():
    v, _ = check(records(line=None, rv=None), model=Scripted("不应被调用"))
    assert v.handoff.reason == "swap_without_parts"


H = Handoff(None, "no_contract", "x")


@pytest.mark.parametrize("kw", [
    {"action": "maybe"},
    {"action": "handoff"},
    {"action": "flag", "waiting": True, "deadline": "ok", "handoff": H},
    {"action": "flag", "waiting": True},
    {"action": "flag", "waiting": True, "deadline": "ok", "basis": ("没读过",)},
    {"action": "handoff", "handoff": Handoff(None, "随便写的", "x")},
])
def test_response_invariants(kw):
    with pytest.raises(ValueError):
        Verdict(TID, seen=(TID,), **kw)
