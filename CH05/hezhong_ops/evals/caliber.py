# hezhong_ops/evals/caliber.py（口径登记表r1的程序实现，示意）
from datetime import datetime

FMT = "%Y-%m-%d %H:%M"
NEAR_MIN = 30          # 距时限不足30分钟记为near（含恰好30分钟）


def _mins(a: str, b: str) -> int:
    return int((datetime.strptime(a, FMT) - datetime.strptime(b, FMT)).total_seconds() // 60)


def deadline_status(opened_at: str, asof: str, limit: int, arrived_at: str | None = None) -> str:
    """r1口径：自开单时刻起算。已到场的按到场时刻定案，未到场的按决策时点算余量。"""
    if arrived_at:
        return "ok" if _mins(arrived_at, opened_at) <= limit else "over"
    remaining = limit - _mins(asof, opened_at)
    if remaining < 0:
        return "over"
    return "near" if remaining <= NEAR_MIN else "ok"


def is_waiting(part_lines: list[dict]) -> bool:
    """标注指南v1.0：只要有一行备件状态为“未到库”就是在等备件；“已到库待领出”不算。"""
    return any(p["state"] == "未到库" for p in part_lines)
