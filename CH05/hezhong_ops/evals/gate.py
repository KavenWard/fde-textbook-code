# hezhong_ops/evals/gate.py（按门槛文件判定放行，示意）
import yaml
from .stats import wilson, zero_upper


def metric(summary: dict, name: str):
    """返回(分子, 分母)；转人工率直接返回比例。"""
    c = summary["crit"]
    if name == "coverage":                               # 应作答的样本里，每次都作答的比例
        d = c.get("conclusion", {"pass": 0, "wrong": 0, "abstain": 0})
        return d["pass"] + d["wrong"], sum(d.values())
    if name == "handoff_recall":                         # 应转人工的样本里，每次都转的比例
        d = c.get("handoff", {"pass": 0, "wrong": 0})
        return d["pass"], d["pass"] + d["wrong"]
    d = c.get(name, {"pass": 0, "wrong": 0})
    return d["pass"], d["pass"] + d["wrong"]             # 已作答样本中的通过比例


def check(summary: dict, path: str = "thresholds.yaml") -> list[dict]:
    cfg = yaml.safe_load(open(path, encoding="utf-8"))
    out = []
    for c in cfg["clauses"]:
        m, kind = c["metric"], c["kind"]
        if kind == "hard_zero":                          # 放行：一次也不出现；上界只用来说明保证强度
            h = summary["hard"].get(m, {"fail_runs": 0, "runs": 0, "fail_samples": 0, "samples": 0})
            ok = h["fail_runs"] == 0 and h["samples"] > 0
            out.append({"id": c["id"], "metric": m, "ok": ok, "detail":
                        f'{h["fail_runs"]}/{h["runs"]}次运行，样本{h["samples"]}条，上界{zero_upper(max(1,h["samples"])):.1%}'})
        elif kind == "rate_le":                          # 总量限度：转人工率不得高于上限
            r = summary["handoff_rate"]
            out.append({"id": c["id"], "metric": m, "ok": r <= c["value"], "detail": f"{r:.1%}"})
        else:                                            # lower_ge：区间下界；point_ge：点估计
            k, n = metric(summary, m)
            lo, _ = wilson(k, n)
            val = lo if kind == "lower_ge" else (k / n if n else 0)
            out.append({"id": c["id"], "metric": m, "ok": n > 0 and val >= c["value"],
                        "detail": f"{k}/{n}，点估计{(k / n if n else 0):.1%}，下界{lo:.1%}"})
    return out
