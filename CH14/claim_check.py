from evidence_check import check_evidence

OPS = {"sum": sum, "count": len, "max": max, "min": min}

def check_claim(claim, evs, store, reader_labels, inputs=()):
    """断言的校验：先看有无证据，再按断言类型提要求。"""
    if not evs:
        return ["no_evidence"]                # 无据
    bad = [c for e in evs for c in check_evidence(e, store, reader_labels)]
    if claim["kind"] == "inference" and \
            not any(e.get("role") == "independent" for e in evs):
        bad.append("no_independent")          # 推断缺少独立证据
    if claim["kind"] == "derived":
        f = OPS.get(claim["op"])
        if f is None or not inputs or abs(f(inputs) - claim["value"]) > 1e-9:
            bad.append("recompute")           # 复算与报告数值不一致
    return sorted(set(bad))
