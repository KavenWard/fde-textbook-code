# hezhong_ops/evals/runner.py（运行器，示意）
from .graders import grade

def run_all(system, samples, k: int = 3) -> list[dict]:
    """每条样本运行k次；system是任何可调用对象：输入dict，输出dict。"""
    runs = []
    for s in samples:
        for t in range(k):
            try:
                out = system(s.inputs)
            except Exception:           # 系统崩溃按不可解析处理，不中断评估
                out = None
            runs.append({"sid": s.sample_id, "event": s.event_id, "risk": s.risk,
                         "exp": s.expected["action"], "rep": s.origin == "real", "unc": bool(s.uncertain), "trial": t,
                         "out": out, "grades": grade(s, out)})
    return runs

def holdout_summary(system, samples, k: int = 3) -> dict:
    """留出集只返回汇总，不返回样本内容（见aggregate.summarize）。"""
    from .aggregate import summarize
    return summarize(run_all(system, [s for s in samples if s.split == "holdout"], k))
