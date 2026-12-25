# hezhong_ops/evals/swap_report.py（示意）：由运行记录汇总实验指标
from collections import defaultdict

def summarize(rows):
    """rows：每次运行一条，含sid、label、outcome、verdict、first_fails、final_fails。"""
    n = len(rows)
    answered = [r for r in rows if r["outcome"] == "proceed"]
    missed = sum(1 for r in answered
                 if r["label"] == "requires_swap" and r["verdict"] == "no_swap")
    by_sid = defaultdict(list)
    for r in rows:
        by_sid[r["sid"]].append(r)
    released = sum(1 for v in by_sid.values()
                   if all(r["outcome"] == "proceed" for r in v))
    # 样本一致：放行样本中，结论都与标签相同
    agree = sum(1 for v in by_sid.values()
                if all(r["outcome"] == "proceed" and r["verdict"] == r["label"] for r in v))
    # 样本稳定：每次运行的去向与结论都相同
    stable = sum(1 for v in by_sid.values()
                 if len({(r["outcome"], r["verdict"]) for r in v}) == 1)
    return {"first_fail": sum(1 for r in rows if r["first_fails"]) / n,
            "final_fail": sum(1 for r in rows if r["final_fails"]) / n,
            "answered": len(answered) / n, "missed": missed,
            "agree": (agree, released), "stable": (stable, len(by_sid))}
