from math import sqrt

def wilson(k, n, z=1.96):
    """比例的Wilson区间；n为0时返回(0,1)。"""
    if n == 0:
        return (0.0, 1.0)
    p, d = k / n, 1 + z * z / n
    c = p + z * z / (2 * n)
    m = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return ((c - m) / d, (c + m) / d)

def evidence_metrics(claims):
    """claims每项含evs、bad（程序校验失败码）、sup（抽检结果或None）。"""
    n = len(claims)
    with_ev = [c for c in claims if c["evs"]]
    broken = [c for c in with_ev if c["bad"]]
    sampled = [c for c in claims if c.get("sup") is not None]
    k = sum(1 for c in sampled if c["sup"])
    return {"coverage": len(with_ev) / n,
            "broken_rate": len(broken) / max(len(with_ev), 1),
            "no_evidence": n - len(with_ev),
            "support": (k, len(sampled), wilson(k, len(sampled)))}
