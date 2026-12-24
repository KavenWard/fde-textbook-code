"""命令行入口：生成合成数据，检查质量，输出四个采纳指标。python -m hezhong_ops.adoption.report"""
import random
from datetime import datetime, timedelta, timezone

from . import metrics, quality
from .synth import generate, START


def main():
    d = generate()
    ev, now = d["events"], datetime(2026, 4, 1, tzinfo=timezone.utc)
    print(f"事件总数 {len(ev)}")
    print("重复事件", quality.duplicate_count(ev))
    print("展示漏记（孤立响应）", len(quality.orphan_responses(ev)))
    print("时序异常", len(quality.order_violations(ev, now)))
    unm, shared = quality.identity_problems(ev, d["roster"])
    print("未登记账号", unm, "疑似共用账号", shared)
    obs = random.Random(1).sample(d["used_pairs"], 60)
    print(f"抽样对照缺失率 {quality.sample_gap(ev, obs):.3f}")
    clean = quality.dedupe(ev)
    clean = [e for e in clean if e.user_pseudo in d["roster"]]
    w = lambda a, b: (START + timedelta(days=a), START + timedelta(days=b))
    s, e = w(0, 28)
    for name, r in (("用户采纳率", metrics.user_adoption_rate(clean, d["users"], s, e)),
                    ("任务覆盖率", metrics.task_coverage(clean, d["eligible_tasks"], s, e)),
                    ("建议接受率", metrics.suggestion_acceptance(clean, s, e)),
                    ("重复使用率", metrics.repeat_usage(clean, w(0, 14), w(14, 28)))):
        print(f"{name} {r[0]:.3f}（{r[1]}/{r[2]}）")
    raw = metrics.suggestion_acceptance(ev, s, e)
    print(f"未去重时建议接受率 {raw[0]:.3f}（{raw[1]}/{raw[2]}）")


if __name__ == "__main__":
    main()
