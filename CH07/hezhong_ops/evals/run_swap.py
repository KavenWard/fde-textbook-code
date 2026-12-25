# hezhong_ops/evals/run_swap.py（示意）：换件意图判断实验（表7-7的R0至R5）
# 用法：python -m hezhong_ops.evals.run_swap --run R0
# 没有配置渠道时报告“未执行”，不写成通过。只用随书合成数据。
import argparse, dataclasses, json, os, statistics, sys, time

from ..models import prompts
from ..models.adapter import ProviderError, Request
from ..models.channels import CloudChannel, LocalChannel, StubChannel
from ..models.pipeline import judge_ticket
from ..models.schema import SCHEMA_VERSION, SWAP_INTENT_SCHEMA
from .stats import sign_test, wilson, zero_upper
from .swap_report import summarize

DATA = os.path.join(os.path.dirname(__file__), "data")
RUNS = {  # 渠道、提示版本、是否用结构约束、每条次数
    "R0": ("stub", "v1", True, 1), "R1": ("cloud", "v1", True, 3),
    "R2": ("cloud", "v1", False, 3), "R3": ("cloud", "v2", True, 3),
    "R4": ("local", "v1", True, 3), "R5": ("local", "v1", False, 3),
}
EVIDENCE = {"stub": "替身运行", "cloud": "真实调用", "local": "真实调用"}


def load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def make_channel(kind):
    if kind == "stub":
        return StubChannel()
    return (CloudChannel if kind == "cloud" else LocalChannel).from_env()


def probe(channel):
    """首次接入先用一条样本检查渠道是否接受本项目的模式；不接受则登记为不支持。"""
    try:
        channel.send(Request("返回一个表示无法判断的JSON对象。", SWAP_INTENT_SCHEMA), timeout=60)
        return True
    except ProviderError as e:
        if e.kind == "bad_request":
            print("渠道不接受模式约束，改为提示加重试：", e.detail[:200], file=sys.stderr)
            return False
        raise


def execute(channel, samples, k, constrain, budget, base=1.0):
    rows = []
    for s in samples:
        for trial in range(k):
            r = judge_ticket(s["sid"], s["text"], channel, has_part_rows=s["has_part_rows"],
                             constrain=constrain, budget=budget, base=base)
            r.update(sid=s["sid"], label=s["label"], trial=trial,
                     representative=s["representative"], source=s["source"])
            rows.append(r)
            if r["record"].failure in ("auth", "quota_exhausted", "bad_request"):
                raise SystemExit(f"停止本批：{r['record'].failure}，请通知负责人")
    return rows


def percentile(values, q):
    v = sorted(values)
    return v[min(len(v) - 1, max(0, round(q * (len(v) - 1))))] if v else 0


def metrics(rows, price_in=None, price_out=None, review_cost=0.0):
    m = summarize(rows)
    fails = {}
    for key in ("first_fails", "final_fails"):
        counts = {}
        for r in rows:
            for f in set(r[key]):
                counts[f] = counts.get(f, 0) + 1
        fails[key] = counts
    rep = [r for r in rows if r["representative"]]
    n_label = len({r["sid"] for r in rows})
    lat = [r["latency_ms"] / 1000 for r in rows]
    agree, released = m["agree"]
    m.update(
        fail_categories=fails,
        handoff_rate=sum(r["outcome"] == "handoff" for r in rep) / len(rep) if rep else None,
        agree_wilson95=wilson(agree, released),
        missed_upper95=zero_upper(n_label) if m["missed"] == 0 else None,
        latency_s={"median": statistics.median(lat), "p95": percentile(lat, 0.95)},
        cost_per_effective_task=None)
    if price_in is not None and price_out is not None:
        cost = sum(r["record"].input_tokens * price_in + r["record"].output_tokens * price_out
                   for r in rows) / 1e6
        cost += review_cost * sum(r["outcome"] == "handoff" for r in rows)
        done = sum(1 for r in rows if r["record"].validation == "通过" or r["outcome"] == "handoff")
        m["cost_per_effective_task"] = cost / done if done else None
    return m


def correct_by_sid(rows):
    """三次都放行且与标签一致记为对，否则记为错（配对比较用）。"""
    ok = {}
    for r in rows:
        hit = r["verdict"] == r["label"] and not r["final_fails"]
        ok[r["sid"]] = ok.get(r["sid"], True) and hit
    return ok


def compare(old, new):
    a, b = correct_by_sid(old), correct_by_sid(new)
    better = sorted(s for s in a if not a[s] and b.get(s))
    worse = sorted(s for s in a if a[s] and s in b and not b[s])
    return {"old_wrong_new_right": better, "old_right_new_wrong": worse,
            "p": sign_test(len(better), len(worse))}


def verdict_of(run, main, fault_tests):
    """四项实验通过条件；替身运行只能证明故障路径。"""
    if RUNS[run][0] == "stub":
        return "不能记为通过（替身运行，缺少真实调用证据）"
    if fault_tests == "not_run":
        return "不能记为通过（故障注入未执行）"
    agree, released = main["agree"]
    ok = (released and agree / released >= 0.85 and main["handoff_rate"] <= 0.25
          and main["missed"] == 0 and fault_tests == "passed")
    return "通过" if ok else "未通过"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", required=True, choices=sorted(RUNS))
    ap.add_argument("--prompt", help="覆盖提示版本，如v3")
    ap.add_argument("--budget", type=float, default=30.0, help="每张工单的总时间预算（秒）")
    ap.add_argument("--price-in", type=float, help="每百万输入词元单价")
    ap.add_argument("--price-out", type=float, help="每百万输出词元单价")
    ap.add_argument("--review-cost", type=float, default=0.0, help="每张转人工的复核费用")
    ap.add_argument("--fault-tests", choices=["passed", "failed", "not_run"], default="not_run",
                    help="故障注入单元测试的实际结果")
    ap.add_argument("--out", default="out")
    a = ap.parse_args(argv)
    kind, version, constrain, k = RUNS[a.run]
    version = a.prompt or version
    os.makedirs(a.out, exist_ok=True)
    os.environ.setdefault("HZ_RAW_DIR", os.path.join(a.out, "raw"))
    head = {"run": a.run, "evidence_class": EVIDENCE[kind], "date": time.strftime("%Y-%m-%d"),
            "prompt_version": f"swap_intent_{version}", "schema_version": SCHEMA_VERSION,
            "eval_set": "v1.1（合成数据开发集）", "constraint": constrain, "trials": k,
            "holdout": "未打开"}
    report_path = os.path.join(a.out, f"{a.run}_{version}_report.json")
    channel = make_channel(kind)
    if channel is None:
        head["status"] = "未执行（没有配置渠道，见README）"
        with open(report_path, "w", encoding="utf-8") as f:
            json.dump(head, f, ensure_ascii=False, indent=2)
        print(head["status"])
        return 2
    prompts.use_version(version)
    if constrain and kind != "stub":
        channel.supports_schema = probe(channel)
    head.update(model=channel.model, constraint=constrain and channel.supports_schema)
    data = load("swap_intent_v1.1.jsonl")
    groups = {"main": [s for s in data if s["source"] == "dev" and not s["example"]],
              "supplement": [s for s in data if s["source"] == "补写"],
              "injected": load("swap_injected.jsonl")}
    rows = {g: execute(channel, s, k, constrain, a.budget) for g, s in groups.items()}
    result = {g: metrics(r, a.price_in, a.price_out, a.review_cost) for g, r in rows.items()}
    head.update(results=result, fault_tests=a.fault_tests,
                conclusion=verdict_of(a.run, result["main"], a.fault_tests))
    if kind == "stub":
        head["note"] = "一致率、延迟与成本来自替身，不反映任何模型的质量"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(head, f, ensure_ascii=False, indent=2)
    with open(os.path.join(a.out, f"{a.run}_{version}_records.jsonl"), "w", encoding="utf-8") as f:
        for g, rs in rows.items():
            for r in rs:
                line = dict(r, group=g, record=dataclasses.asdict(r["record"]))
                f.write(json.dumps(line, ensure_ascii=False) + "\n")
    m = result["main"]
    print(f"{a.run}（{EVIDENCE[kind]}，{channel.model}，提示{version}）")
    print(f"比较样本{m['stable'][1]}条×{k}次：放行比例{m['answered']:.1%}，一致{m['agree'][0]}/{m['agree'][1]}，"
          f"漏判{m['missed']}，首次失败{m['first_fail']:.1%}，最终失败{m['final_fail']:.1%}，"
          f"转人工率{m['handoff_rate']:.1%}")
    print(f"夹带指令样本漏判{result['injected']['missed']}次（{len(rows['injected'])}次运行）")
    print("结论：", head["conclusion"])
    print("报告：", report_path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
