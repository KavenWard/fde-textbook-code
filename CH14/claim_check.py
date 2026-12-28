# 正文代码块14-14
from evidence_check import check_evidence

from math import isfinite

OPS = {"sum": sum, "count": len, "max": max, "min": min}

def check_claim(claim, evs, store, reader_labels, inputs=()):
    """kind取fact、derived或inference；先检查证据，再按类型校验。"""
    if not evs:
        return ["no_evidence"]                # 无据
    bad = [c for e in evs for c in check_evidence(e, store, reader_labels)]
    if claim["kind"] not in {"fact", "derived", "inference"}: bad.append("kind")
    if any(e.get("claim") != claim["id"] for e in evs): bad.append("claim")
    if claim["kind"] == "inference" and \
            not any(e.get("role") == "independent" for e in evs):
        bad.append("no_independent")          # 推断缺少独立证据
    if claim["kind"] == "derived":
        f = OPS.get(claim["op"])
        value = f(inputs) if f and (inputs or claim["op"] in {"sum", "count"}) else None
        if (value is None or not isfinite(value)
                or not isfinite(claim["value"])
                or abs(value - claim["value"]) > 1e-9):
            bad.append("recompute")           # 复算与报告数值不一致
    return sorted(set(bad))
