# 正文代码块13-14　分题型评估与逐级消融
from collections import defaultdict
from .metrics import mean_metrics
from .evalset import violations

def run(items, retrieve, registry, k=5):
    """items：[{"q", "type", "gold": 块标识集合, "allow": 本次主体的可见性函数}]；
    retrieve(q, allow, k)：按相关度降序返回块标识。返回(分层指标, 零出现违规)。"""
    runs, bad = defaultdict(list), []
    for it in items:
        ranked = retrieve(it["q"], it["allow"], k)
        bad += [(it["q"], *v) for v in violations(ranked, registry, it["allow"])]
        runs[it["type"]].append((ranked, it["gold"]))
    return {t: mean_metrics(r, k) for t, r in runs.items() if any(g for _, g in r)}, bad

def ablate(items, configs, registry, k=5):
    """configs：名称到retrieve函数，按升级顺序排列；一次只改一个变量。"""
    return {name: run(items, fn, registry, k) for name, fn in configs.items()}
