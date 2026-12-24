

def lag_quantile(deltas_min, q=0.05):
    s = sorted(deltas_min)
    return s[int(q * (len(s) - 1))]


def suspect_offset(deltas_min, q=0.05, mid=15):
    """配对时间差（分钟）。假设最快的一小部分配对滞后在0到45分钟之间（示意），
    其余部分即为整小时的候选偏移；只用于发现问题，不用于修正。"""
    lo = lag_quantile(deltas_min, q)
    return round((lo - mid) / 60)


def violation_rate(pairs):
    """因果约束：结束不得早于开始。pairs为（开始，结束）列表。"""
    bad = sum(1 for s, e in pairs if e < s)
    return bad / len(pairs)
