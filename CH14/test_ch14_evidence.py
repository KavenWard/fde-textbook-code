from evidence_check import check_evidence, digest
from claim_check import check_claim
from evidence_capture import capture
from evidence_metrics import wilson, evidence_metrics

TEXT = "备件P-30218到库时间为10:20，预留给另一张工单。"

def mk():
    return {"DOC1": {"version": "v2", "text": TEXT, "label": "internal"}}

def test_capture_and_pass():
    st = mk()
    ev = capture(st, "DOC1", 0, 20, "c1")
    assert ev["sha256"] == digest(TEXT[0:20])
    assert check_evidence(ev, st, {"internal"}) == []

def test_version_only():
    st = mk(); ev = capture(st, "DOC1", 0, 20, "c1")
    st["DOC1"]["version"] = "v3"
    assert check_evidence(ev, st, {"internal"}) == ["version"]

def test_version_and_content():
    st = mk(); ev = capture(st, "DOC1", 0, 20, "c1")
    st["DOC1"]["version"] = "v3"
    st["DOC1"]["text"] = TEXT.replace("10:20", "11:05")
    assert check_evidence(ev, st, {"internal"}) == ["version", "content"]

def test_missing_and_invisible():
    st = mk(); ev = capture(st, "DOC1", 0, 20, "c1")
    assert check_evidence(ev, {}, {"internal"}) == ["missing"]
    assert check_evidence(ev, st, {"public"}) == ["invisible"]

def test_empty_span_rejected():
    try:
        capture(mk(), "DOC1", 5, 5, "c1")
    except ValueError:
        return
    assert False

def test_claim_rules():
    st = mk(); ev = capture(st, "DOC1", 0, 20, "c1")
    rec = {"id": "c1", "kind": "fact"}
    assert check_claim(rec, [], st, {"internal"}) == ["no_evidence"]
    assert check_claim(rec, [ev], st, {"internal"}) == []
    inf = {"id": "c1", "kind": "inference"}
    assert check_claim(inf, [ev], st, {"internal"}) == ["no_independent"]
    ev2 = dict(ev, role="independent")
    assert check_claim(inf, [ev2], st, {"internal"}) == []
    assert "kind" in check_claim({"id": "c1", "kind": "guess"}, [ev], st, {"internal"})
    assert check_claim({"id": "c2", "kind": "fact"}, [ev], st, {"internal"}) == ["claim"]

def test_derived():
    st = mk(); ev = capture(st, "DOC1", 0, 20, "c1")
    d = {"id": "c1", "kind": "derived", "op": "sum", "value": 6.5}
    assert check_claim(d, [ev], st, {"internal"}, inputs=[2.5, 4.0]) == []
    assert check_claim(d, [ev], st, {"internal"}, inputs=[2.5, 4.5]) == ["recompute"]
    assert check_claim(dict(d, op="avg"), [ev], st, {"internal"}, [1]) == ["recompute"]

def test_wilson_and_metrics():
    lo, hi = wilson(18, 20)
    assert round(lo, 2) == 0.70 and round(hi, 2) == 0.97
    assert wilson(0, 0) == (0.0, 1.0)
    claims = ([{"evs": [1], "bad": [], "sup": "支持"}] * 35
              + [{"evs": [1], "bad": [], "sup": "不支持"}] * 2
              + [{"evs": [1], "bad": ["version"], "sup": None}] * 4
              + [{"evs": [], "bad": ["no_evidence"], "sup": None}] * 3)
    m = evidence_metrics(claims)
    assert m["no_evidence"] == 3
    assert round(m["coverage"], 3) == round(41 / 44, 3)
    assert round(m["broken_rate"], 3) == round(4 / 41, 3)
    assert m["support"][:2] == (35, 37)

def test_exercise_numbers():
    from datetime import datetime as D, timedelta
    from net_time import net_duration
    t = lambda h, m=0: D(2026, 1, 1, h, m)
    waits = [(t(10), t(12, 30)), (t(12), t(13))]
    assert net_duration(t(8), t(17), waits) == timedelta(hours=6)
    assert timedelta(hours=9) - timedelta(hours=2.5) - timedelta(hours=1) == timedelta(hours=5.5)
    lo, hi = wilson(36, 40)
    assert (round(lo, 2), round(hi, 2)) == (0.77, 0.96)
    assert round(46 / 50, 2) == 0.92 and round(3 / 46, 3) == 0.065
