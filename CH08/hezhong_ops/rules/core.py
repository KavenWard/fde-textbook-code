# hezhong_ops/rules/core.py（示意）：核对规则。纯函数，不读系统时钟和外部状态。
import os, re
from dataclasses import dataclass
from datetime import datetime, timedelta

import yaml

HERE = os.path.dirname(os.path.abspath(__file__))
FMT = "%Y-%m-%d %H:%M"
PART_STATES = ("未到库", "已到库", "已到库待领出", "已领出")
CLOCK_STARTS = ("opened_at", "notified_at")
VALUE_ORDER = ("cannot_judge", "no_swap", "requires_swap")

# 不相容的状态组合（备件行状态，预留记录状态）。新增一种组合只需增加一行。
INCOMPATIBLE = {
    ("未到库", "已预留，待外场领出"),
    ("未到库", "已出库"),
    ("已到库", "缺货，待采购到库"),
    ("已到库", "已出库"),
    ("已到库", "已预留给其他工单"),
    ("已到库待领出", "缺货，待采购到库"),
    ("已到库待领出", "已出库"),
    ("已到库待领出", "已预留给其他工单"),
    ("已领出", "缺货，待采购到库"),
    ("已领出", "已预留，待外场领出"),
}


@dataclass(frozen=True)
class Params:
    rules_version: str
    clock_start: str | None
    near_minutes: int
    conservative_rule: bool
    model_enabled: bool


def load_yaml(name):
    with open(os.path.join(HERE, name), encoding="utf-8") as f:
        return yaml.safe_load(f)


def load_params(**override):
    return Params(**{**load_yaml("params.yaml"), **override})


def load_words(path="swap_words.yaml"):
    """载入清单并做模式校验，不合格则启动失败。"""
    words = load_yaml(path)
    for w in words:
        if set(w) - {"temp"} != {"word", "match", "value", "source"}:
            raise ValueError(f"清单字段不合法：{w}")
        if w["match"] not in ("contains", "regex") or w["value"] not in VALUE_ORDER:
            raise ValueError(f"清单取值不合法：{w}")
        if w["match"] == "regex":
            re.compile(w["word"])
    return words


def is_waiting(part_rows) -> bool:
    """任一备件行为“未到库”即在等；“已到库待领出”和“已领出”不算。"""
    return any(p["state"] == "未到库" for p in part_rows)


def deadline_status(start: str, now: str, limit: int, near: int, arrived_at: str | None = None) -> str:
    """余量=起点+响应时限-当前时刻。已到场的按到场时刻定案（口径登记表r1）。"""
    due = datetime.strptime(start, FMT) + timedelta(minutes=limit)
    if arrived_at:
        return "ok" if datetime.strptime(arrived_at, FMT) <= due else "over"
    left = (due - datetime.strptime(now, FMT)).total_seconds() / 60
    if left < 0:
        return "over"
    return "near" if left <= near else "ok"


def conflicts(part_rows, reservations):
    """返回相互矛盾的(备件行编号, 预留记录编号)。"""
    return [(pid, rid) for pid, p in part_rows.items() for rid, r in reservations.items()
            if p["part_id"] == r["part_id"] and (p["state"], r["state"]) in INCOMPATIBLE]


def diverged(part_rows):
    """返回同一备件状态不同的备件行编号。"""
    by_part = {}
    for pid, p in part_rows.items():
        by_part.setdefault(p["part_id"], []).append((pid, p["state"]))
    return [pid for rows in by_part.values() if len({s for _, s in rows}) > 1 for pid, _ in rows]


def swap_intent(text: str, words) -> tuple[str, list]:
    """返回(取值, 命中条目)。没有任何命中时为no_swap。"""
    hits = [w for w in words
            if (re.search(w["word"], text) if w["match"] == "regex" else w["word"] in text)]
    for value in VALUE_ORDER:
        if any(w["value"] == value for w in hits):
            return value, hits
    return "no_swap", hits


def hints_parts(text: str, hint_words) -> bool:
    return any(w in text for w in hint_words)
