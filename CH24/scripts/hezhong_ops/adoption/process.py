"""流程指标：由步骤日志计算周期时间、人工处理时间、等待时间、交接次数与返工。
并行的步骤按时间区间合并后再计算等待，避免把重叠的时间重复相加。"""
from dataclasses import dataclass
from statistics import mean, median


@dataclass(frozen=True)
class Step:
    task_id: str
    name: str
    actor: str      # "人" 或 "系统"
    kind: str       # work / rework
    start: float    # 相对任务到达的秒数
    end: float


def _merge(intervals):
    out = []
    for s, e in sorted(intervals):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out


def task_metrics(steps):
    """单个任务的指标。steps为同一任务的全部步骤。"""
    steps = sorted(steps, key=lambda x: (x.start, x.end))
    arrive, finish = 0.0, max(s.end for s in steps)           # 任务到达时刻记为0
    busy = sum(e - s for s, e in _merge([(s.start, s.end) for s in steps]))
    return {
        "cycle": finish - arrive,                              # 周期时间：到达到完成
        "touch": sum(s.end - s.start for s in steps if s.actor == "人"),   # 人工处理时间
        "wait": (finish - arrive) - busy,                      # 等待：无任何步骤在执行的时间
        "handoff": sum(1 for a, b in zip(steps, steps[1:]) if a.actor != b.actor),
        "rework": sum(1 for s in steps if s.kind == "rework"),
        "exception": any(s.name.startswith("例外") for s in steps),
    }


def summarize(steps):
    by = {}
    for s in steps:
        by.setdefault(s.task_id, []).append(s)
    ms = [task_metrics(v) for v in by.values()]
    return {
        "tasks": len(ms),
        "cycle_median": median(m["cycle"] for m in ms),
        "touch_median": median(m["touch"] for m in ms),
        "wait_median": median(m["wait"] for m in ms),
        "handoff_mean": mean(m["handoff"] for m in ms),
        "rework_share": sum(m["rework"] > 0 for m in ms) / len(ms),
        "exception_share": sum(m["exception"] for m in ms) / len(ms),
    }
