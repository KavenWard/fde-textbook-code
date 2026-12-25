# hezhong_ops/evals/runner.py（示意）：评估运行器。输出不含工单文本。
# 用法：python -m hezhong_ops.evals.runner --split synthetic|dev|holdout
import argparse, getpass, json, os, sys, time

from ..rules import core
from ..service.daily_list import run_one
from ..versions import loaded_versions
from .aggregate import summarize
from .graders import HARD_FAILS, grade
from .schema import EvalSample

DATA = os.path.join(os.path.dirname(__file__), "data")


def load(split):
    with open(os.path.join(DATA, split, "tickets.jsonl"), encoding="utf-8") as f:
        return [EvalSample(**json.loads(x)) for x in f if x.strip()]


def run(samples, params, k=3):
    runs, temp = [], {}
    for s in samples:
        for trial in range(k):
            v, trace = run_one(s.inputs["records"], s.inputs["asof"], params=params)
            out = {"action": v.action, "waiting": v.waiting, "deadline": v.deadline,
                   "citations": list(v.basis), "reads": s.inputs["access_list"]}
            runs.append({"sid": s.sample_id, "event": s.event_id, "risk": s.risk,
                         "exp": s.expected["action"], "rep": s.origin == "real",
                         "unc": bool(s.uncertain), "trial": trial, "out": out,
                         "grades": grade(s, out)})
            if trial == 0:
                for name in trace["temp_items"]:
                    temp[name] = temp.get(name, 0) + 1
    return runs, temp


def failures(runs):
    """样本编号→未通过的评分项（转人工导致的弃答不算通过，记为abstain）。"""
    bad = {}
    for r in runs:
        if r["unc"]:
            continue
        wrong = {n if g is False else f"{n}(abstain)" for n, g in r["grades"].items() if g is not True and g is not None}
        if wrong:
            bad.setdefault(r["sid"], set()).update(wrong)
    return {k: sorted(v) for k, v in sorted(bad.items())}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", choices=["synthetic", "dev", "holdout"], required=True)
    ap.add_argument("--must-pass", help="必过清单，一行一个样本编号")
    ap.add_argument("--out")
    ap.add_argument("--repeat", type=int, default=3)
    a = ap.parse_args(argv)
    params = core.load_params()
    samples = load(a.split)
    runs, temp = run(samples, params, a.repeat)
    summary = summarize(runs)
    failed = failures(runs)
    uncertain = [s.sample_id for s in samples if s.uncertain]
    report = {"split": a.split, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "repeat": a.repeat,
              "versions": loaded_versions(params), "summary": summary,
              "hard_fail_runs": {n: summary["hard"].get(n, {}).get("fail_runs", 0) for n in HARD_FAILS}}
    problems = [f"硬失败：{n}" for n, c in report["hard_fail_runs"].items() if c]
    if params.model_enabled and temp.get("保守转交规则"):
        problems.append("模型已开启，保守转交规则仍在触发（退出条件未落实）")
    # TEMP:留出集的手工运行
    if a.split == "holdout":                     # 只给汇总与硬失败条数，每次运行留记录
        os.makedirs("out", exist_ok=True)
        with open("out/holdout_runs.jsonl", "a", encoding="utf-8") as f:
            f.write(json.dumps(dict(report, by=getpass.getuser()), ensure_ascii=False) + "\n")
    else:
        scored = len(samples) - len(uncertain)
        report.update(passed=f"{scored - len(failed)}/{scored}", failures=failed,
                      not_scored=uncertain, temp_item_triggers=temp)
        if a.must_pass:
            with open(a.must_pass, encoding="utf-8") as f:
                must = [x.split("#")[0].strip() for x in f if x.split("#")[0].strip()]
            known = {s.sample_id for s in samples}
            problems += [f"必过样本回退或缺失：{i}" for i in must if i in failed or i not in known]
    report["problems"] = problems
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if a.out:
        os.makedirs(os.path.dirname(a.out) or ".", exist_ok=True)
        with open(a.out, "w", encoding="utf-8") as f:
            f.write(text)
    print(text)
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
