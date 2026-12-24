"""运行：在pkg目录下执行 python -m pytest tests（需要PyYAML）。"""
import os
from collections import Counter
from hezhong_ops.evals import dataset, controls
from hezhong_ops.evals.graders_report import grade_report, passed

HERE = os.path.dirname(os.path.dirname(__file__))
YAML = os.path.join(HERE, "hezhong_ops", "evals", "thresholds.yaml")


def test_tickets_valid_and_balanced():
    S = dataset.load_tickets()
    assert dataset.validate(S) == []
    assert Counter(s.split for s in S) == {"dev": 60, "holdout": 40}
    rep = [s for s in S if s.origin == "real"]
    assert len(rep) == 80 and sum(s.split == "holdout" for s in rep) == 32
    high = [s for s in S if s.risk == "high" and s.expected["action"] == "handoff"]
    assert sum(s.split == "holdout" for s in high) == 2


def test_controls_on_v1():
    controls.selftest(YAML, dataset.load_tickets())


def test_reports():
    R = dataset.load_reports()
    assert dataset.validate(R) == [] and Counter(s.split for s in R) == {"dev": 20, "holdout": 10}
    for s in R:                                   # 照抄标签的报告应通过，乱序时间线不通过
        e = s.expected
        good = {"timeline": e["timeline"], "root_cause": e["root_cause"], "citations": e["evidence"]}
        assert passed(grade_report(s, good))
        bad = dict(good, timeline=list(reversed(e["timeline"])))
        assert not grade_report(s, bad)["timeline"]
        assert not passed(grade_report(s, dict(good, citations=["AL-0000000"])))


def test_kappa_holdout():
    h = [s for s in dataset.load_tickets() if s.split == "holdout"]
    k = dataset.kappa([s.labels[0]["action"] for s in h], [s.labels[1]["action"] for s in h])
    assert 0.80 < k < 0.86
