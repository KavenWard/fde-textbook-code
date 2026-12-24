"""推广闸门：逐层（班组、区域）检查，不只看合并均值；样本不足的层标为“不足以判断”。"""
OPS = {">=": lambda a, b: a >= b, "<=": lambda a, b: a <= b}


def gate_report(strata, gates, min_users=5):
    """strata：{层名: {"users": n, 指标名: 值}}；gates：{指标名: (比较符, 阈值)}。
    返回{层名: ("通过"|"未通过"|"不足以判断", 未满足的指标列表)}。"""
    out = {}
    for name, s in strata.items():
        if s["users"] < min_users:
            out[name] = ("不足以判断", [])
            continue
        bad = [m for m, (op, v) in gates.items() if not OPS[op](s[m], v)]
        out[name] = ("未通过" if bad else "通过", bad)
    return out


def pooled(strata, metric):
    """按用户数加权的合并值，用来演示合并均值如何掩盖个别层。"""
    n = sum(s["users"] for s in strata.values())
    return sum(s[metric] * s["users"] for s in strata.values()) / n


def can_expand(report):
    """进入下一阶段：所有层均通过才放行；任一层未通过或不足以判断都不放行。"""
    return all(v[0] == "通过" for v in report.values())
