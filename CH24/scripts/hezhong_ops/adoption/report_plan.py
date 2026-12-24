"""命令行入口：流程指标对照与采纳计划检查。python -m hezhong_ops.adoption.report_plan [adoption_plan.yaml]
全部数据为合成的示意数据；流程指标只演示怎样计算，不证明新流程更好。"""
import sys

import yaml

from . import plan_check as P, process as Q, synth_process as S


def main(path="adoption_plan.yaml"):
    b, a = Q.summarize(S.before()), Q.summarize(S.after())
    print(f"{'指标':<10}{'改造前':>10}{'改造后':>10}")
    for k, name, f in (("cycle_median", "周期时间中位数（分）", lambda x: x / 60), ("touch_median", "人工处理时间中位数（分）", lambda x: x / 60),
                       ("wait_median", "等待时间中位数（分）", lambda x: x / 60), ("handoff_mean", "交接次数均值", lambda x: x),
                       ("rework_share", "有返工的任务占比", lambda x: x), ("exception_share", "走例外路径的任务占比", lambda x: x)):
        print(f"{name:<14}{f(b[k]):>10.2f}{f(a[k]):>10.2f}")
    plan = yaml.safe_load(open(path, encoding="utf8"))
    err, warn = P.check_plan(plan)
    print("采纳计划检查：错误", err or "无", "；警告", warn or "无")
    p = plan["pilot"]
    print(f"试用{p['expected_tasks']}个任务，建议接受率0.80时区间半宽约{P.interval_halfwidth(round(p['expected_tasks'] * 0.8), p['expected_tasks']):.1%}")
    for n in (120, 300, 540):
        w, lo, hi = P.expected_over_reliance_interval(n, p["wrong_rate"], p["over_rate"])
        print(f"标注{n}条：预计错误建议{w}条，过度依赖率40%时区间{lo:.1%}至{hi:.1%}")


if __name__ == "__main__":
    main(*sys.argv[1:])
