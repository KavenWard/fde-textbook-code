"""运行：在pkg目录下执行 python -m pytest tests（需要PyYAML）。"""
import os
from hezhong_ops.evals import controls
from hezhong_ops.evals.stats import wilson, min_passes, zero_upper, answer_threshold

HERE = os.path.dirname(os.path.dirname(__file__))

def test_selftest():
    controls.selftest(os.path.join(HERE, "hezhong_ops", "evals", "thresholds.yaml"))

def test_stats():
    assert min_passes(40, 0.90) == 40 and min_passes(100, 0.90) == 96
    assert abs(zero_upper(40) - 0.0722) < 1e-3
    assert abs(answer_threshold(5, 60) - (1 - 5 / 60)) < 1e-9
    lo, hi = wilson(68, 80); assert abs(lo - 0.756) < 1e-3
