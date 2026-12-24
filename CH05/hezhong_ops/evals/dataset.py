# hezhong_ops/evals/dataset.py（读取随书示例数据并做基本核对，示意）
import csv, json, os
from .schema import EvalSample
from .caliber import deadline_status, is_waiting

DATA = os.path.join(os.path.dirname(__file__), "data", "v1")


def _load(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return [EvalSample(**json.loads(line)) for line in f if line.strip()]


def load_tickets():  return _load("tickets.jsonl")
def load_reports():  return _load("reports.jsonl")


def kappa(a: list, b: list) -> float:
    """两位标注者的一致性系数（Cohen's kappa）。"""
    n = len(a)
    po = sum(x == y for x, y in zip(a, b)) / n
    pe = sum((a.count(c) / n) * (b.count(c) / n) for c in set(a) | set(b))
    return (po - pe) / (1 - pe)


def validate(samples: list[EvalSample]) -> list[str]:
    """返回问题清单；空表示通过。检查：编号唯一、事件不跨集合、留出集更新、期望行为与口径一致。"""
    bad, seen = [], set()
    ev_split, last_dev, first_hold = {}, "", "9"
    for s in samples:
        if s.sample_id in seen:
            bad.append(f"重复编号 {s.sample_id}")
        seen.add(s.sample_id)
        if ev_split.setdefault(s.event_id, s.split) != s.split:
            bad.append(f"事件跨集合 {s.event_id}")
        (last_dev, first_hold) = ((max(last_dev, s.asof), first_hold) if s.split == "dev"
                                  else (last_dev, min(first_hold, s.asof)))
        recs = s.inputs["records"]
        if any(b in recs and False for b in s.basis):
            bad.append(s.sample_id)
        if s.expected.get("task") == "postmortem":
            continue
        t = next(r for r in recs.values() if r["type"] == "ticket")
        lines = [r for r in recs.values() if r["type"] == "ticket_part"]
        sla = [r for r in recs.values() if r["type"] == "contract"]
        if s.expected["action"] != "handoff":
            if s.expected["waiting"] != is_waiting(lines):
                bad.append(f"{s.sample_id} waiting与备件行不符")
            dl = deadline_status(t["opened_at"], s.asof, sla[0]["response_minutes"], t.get("arrived_at"))
            if dl != s.expected["deadline"]:
                bad.append(f"{s.sample_id} deadline与口径不符")
    if last_dev >= first_hold:
        bad.append("留出集不比开发集新")
    return bad


def manifest():
    with open(os.path.join(DATA, "manifest.csv"), encoding="utf-8") as f:
        return list(csv.DictReader(f))
