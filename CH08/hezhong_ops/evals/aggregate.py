# hezhong_ops/evals/aggregate.py（按样本汇总，示意）
from collections import defaultdict
from .graders import HARD_FAILS


def summarize(runs: list[dict]) -> dict:
    """比例条款按样本汇总：每次都通过才算通过（pass^k）；硬失败项按运行次数统计。"""
    by_s = defaultdict(list)
    for r in runs:
        by_s[r["sid"]].append(r)
    crit = defaultdict(lambda: {"pass": 0, "wrong": 0, "abstain": 0})
    hard = defaultdict(lambda: {"fail_runs": 0, "runs": 0, "fail_samples": 0, "samples": 0})
    unc_n = 0
    for rs in by_s.values():
        unc = rs[0].get("unc", False)               # 含糊样本不进比例条款的分母，单独报条数
        unc_n += unc
        for n in {n for r in rs for n in r["grades"]}:
            vals = [r["grades"].get(n) for r in rs]
            if vals.count(None) == len(vals):
                continue                                  # 该项对这条样本不适用
            if n in HARD_FAILS:
                bad = vals.count(False)
                h = hard[n]
                h["fail_runs"] += bad
                h["runs"] += len(vals)
                h["fail_samples"] += bad > 0
                h["samples"] += 1
            elif unc:
                continue
            elif False in vals:
                crit[n]["wrong"] += 1
            elif "abstain" in vals:
                crit[n]["abstain"] += 1                   # 转过人工，另计覆盖率
            else:
                crit[n]["pass"] += 1
    rep = [r for r in runs if r["rep"]]          # 转人工率只在代表性样本上算
    handed = sum(1 for r in rep if isinstance(r["out"], dict) and r["out"].get("action") == "handoff")
    return {"n_samples": len(by_s), "n_runs": len(runs),
            "crit": {k: dict(v) for k, v in crit.items()},
            "hard": {k: dict(v) for k, v in hard.items()},
            "handoff_rate": handed / max(1, len(rep)), "uncertain": unc_n}
