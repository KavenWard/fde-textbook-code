import math
import pytest
from datetime import datetime, timedelta
from alarm_pair import pair_alarms
from seg_gap import segment_by_gap
from net_time import merge_intervals, net_duration
from route_check import validate_route
from plan_run import run_plan

T = lambda h, m=0: datetime(2026, 11, 3, h, m)
M = timedelta(minutes=1)

def test_pair_basic_and_open():
    ev = [(T(2, 3), "NE1", "断电", "raise"), (T(2, 10), "NE1", "断电", "clear"),
          (T(3), "NE2", "高温", "raise")]
    segs, st = pair_alarms(ev)
    assert len(segs) == 2 and segs[0]["end"] == T(2, 10) and segs[1]["end"] is None
    assert st["orphan_clear"] == 0

def test_repeat_flap_orphan():
    ev = [(T(2, 0), "A", "x", "raise"), (T(2, 1), "A", "x", "raise"),     # 重复
          (T(2, 5), "A", "x", "clear"), (T(2, 8), "A", "x", "raise"),     # 3分钟内再起：抖动
          (T(2, 20), "A", "x", "clear"),
          (T(2, 30), "B", "y", "clear"),                                  # 无起点
          (T(2, 40), "A", "x", "raise")]                                  # 间隔20分钟：新段
    segs, st = pair_alarms(ev)
    assert len(segs) == 2
    assert segs[0]["repeat"] == 1 and segs[0]["flaps"] == 1 and segs[0]["end"] == T(2, 20)
    assert segs[1]["start"] == T(2, 40) and segs[1]["end"] is None
    assert st["orphan_clear"] == 1

def test_segment_gap_sensitivity():
    ts = [T(2, 0), T(2, 4), T(2, 12), T(2, 25), T(2, 33)]    # 间隔4、8、13、8分钟
    assert len(segment_by_gap(ts, 5 * M)) == 4
    assert len(segment_by_gap(ts, 10 * M)) == 2
    assert len(segment_by_gap(ts, 15 * M)) == 1
    assert segment_by_gap([], 5 * M) == []

def test_net_duration_overlap():
    waits = [(T(3), T(5)), (T(4, 30), T(6))]
    assert net_duration(T(2, 3), T(9, 3), waits) == timedelta(minutes=240)
    naive = timedelta(hours=7) - sum((e - s for s, e in waits), timedelta())
    assert naive == timedelta(minutes=210)                   # 重叠被扣了两次
    assert merge_intervals(waits) == [[T(3), T(6)]]
    assert net_duration(T(2), T(4), [(T(1), T(2, 30)), (T(5), T(6))]) == timedelta(minutes=90)
    assert merge_intervals([(T(1), T(2)), (T(2), T(3))]) == [[T(1), T(3)]]   # 首尾相接

ALL = {"sql", "docs", "multi", "timeline"}
def test_validate_route():
    ok = {"route": "timeline", "confidence": 0.9, "time_range": (T(1), T(2))}
    assert validate_route(ok, ["linked"], ALL) == ("timeline", "通过")
    assert validate_route({"route": "predict"}, [], ALL)[0] == "clarify"
    assert validate_route({"route": "refuse"}, [], ALL)[0] == "refuse"
    assert validate_route(ok, ["linked"], {"sql"})[0] == "refuse"
    assert validate_route({**ok, "confidence": 0.5}, ["linked"], ALL)[0] == "clarify"
    assert validate_route(ok, ["linked", "ambiguous"], ALL)[0] == "clarify"
    assert validate_route(ok, [], ALL)[0] == "clarify"
    assert validate_route({**ok, "time_range": (T(2), T(1))}, ["linked"], ALL)[0] == "clarify"
    assert validate_route({"route": "sql", "confidence": 0.9}, [], ALL)[0] == "sql"

def test_run_plan():
    H = {"link": lambda q: "HZ-S-E-0173",
         "tl": lambda site: [1, 2],
         "bad": lambda **k: 1 / 0,
         "docs": lambda **k: "手册"}
    nodes = {"n1": {"cap": "link", "deps": [], "args": {"q": "E173"}},
             "n2": {"cap": "tl", "deps": ["n1"], "args": {}},
             "n3": {"cap": "docs", "deps": ["n2"], "args": {}}}
    nodes["n2"]["args"] = {}
    H["tl"] = lambda n1: [1, 2]
    r = run_plan(nodes, H)
    assert r["n3"][0] == "ok" and r["n2"] == ("ok", [1, 2])
    nodes["n2"]["cap"] = "bad"
    r = run_plan(nodes, H)
    assert r["n2"][0] == "failed" and r["n3"] == ("skipped", None)
    with pytest.raises(ValueError):
        run_plan({"a": {"cap": "link", "deps": ["b"], "args": {}},
                  "b": {"cap": "link", "deps": ["a"], "args": {}}}, H)
    with pytest.raises(ValueError):
        run_plan({"a": {"cap": "nope", "deps": [], "args": {}}}, H)
    with pytest.raises(ValueError):
        run_plan({"a": {"cap": "link", "deps": ["z"], "args": {}}}, H)

def wilson(k, n, z=1.96):
    p = k / n; d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return c - h, c + h

def test_confusion_example():
    cm = {"S": [36, 1, 2, 0, 1], "R": [1, 22, 2, 0, 0], "M": [3, 2, 9, 1, 0],
          "T": [0, 0, 2, 8, 0], "O": [1, 0, 1, 0, 8]}
    assert [sum(v) for v in cm.values()] == [40, 25, 15, 10, 10]
    diag = sum(cm[k][i] for i, k in enumerate(cm))
    assert diag == 83
    miss = sum(cm["O"][:4])                       # 范围外被判为可答
    assert miss == 2
    lo, hi = wilson(2, 10)
    assert round(lo, 2) == 0.06 and round(hi, 2) == 0.51
    over = sum(cm[k][4] for k in "SRMT")          # 可答被拒
    assert over == 1
    assert sum(cm[k][4] for k in cm) == 9         # 预测为范围外的共9个
    # 示意代价：漏拦50，过拒2，其余误路由5
    cost = 0
    for i, k in enumerate(cm):
        for j, c in enumerate(cm[k]):
            if i == j: continue
            cost += c * (50 if k == "O" else 2 if j == 4 else 5)
    assert cost == 172 and round(100 / 172, 2) == 0.58
