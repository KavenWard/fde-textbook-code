"""建议的依赖度量：过度依赖率（式24-2）、依赖不足率（式24-3）、Wilson区间与橡皮图章信号。
输入是带有独立正确性标注的建议记录；标注必须独立于用户的响应。"""
from dataclasses import dataclass
from math import sqrt
from statistics import median

NAN = float("nan")


@dataclass(frozen=True)
class Review:
    suggestion_id: str
    user_pseudo: str
    correct: bool          # 独立标注：建议本身是否正确
    action: str            # accepted / modified / rejected / handoff / ignored
    kept: bool             # 最终结果是否保留了建议的结论（修改后的归类依据）
    seconds: float         # 展示到响应的耗时
    planted: bool = False  # 是否为植入的已知错误


def relied(r):
    """依赖：接受，或修改后仍保留建议结论。忽略、拒绝、转人工都不算依赖。"""
    return r.action in ("accepted", "modified") and r.kept


def rejected_right(r):
    """拒绝了正确建议：拒绝、转人工，或修改后推翻了结论。忽略不计入分子。"""
    return r.action in ("rejected", "handoff") or (r.action == "modified" and not r.kept)


def wilson(k, n, z=1.96):
    if n == 0:
        return NAN, NAN
    p, d = k / n, 1 + z * z / n
    c, h = p + z * z / (2 * n), z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (c - h) / d, (c + h) / d


def _rate(k, n):
    return (k / n if n else NAN), k, n, wilson(k, n)


def over_reliance(rs):
    """过度依赖率 = 被依赖的错误建议数 / 已展示的错误建议数。返回(率, 分子, 分母, 区间)。"""
    wrong = [r for r in rs if not r.correct]
    return _rate(sum(relied(r) for r in wrong), len(wrong))


def under_reliance(rs):
    """依赖不足率 = 被拒绝的正确建议数 / 已展示的正确建议数。"""
    right = [r for r in rs if r.correct]
    return _rate(sum(rejected_right(r) for r in right), len(right))


def rubber_stamp(rs, fast_s=3.0, accept_floor=0.8, fast_share=0.5, min_n=20):
    """橡皮图章信号：建议接受率高，且被接受的建议中耗时很短的占多数。
    另给出被依赖的错误建议与正确建议的耗时中位数，两者接近说明复核没有区分错对。"""
    n = len(rs)
    if n < min_n:
        return {"flag": None, "n": n}
    used = [r for r in rs if relied(r)]
    acc = len(used) / n
    fast = sum(r.seconds < fast_s for r in used) / len(used) if used else 0.0
    t_wrong = median([r.seconds for r in used if not r.correct]) if any(not r.correct for r in used) else NAN
    t_right = median([r.seconds for r in used if r.correct]) if any(r.correct for r in used) else NAN
    return {"flag": acc >= accept_floor and fast >= fast_share, "n": n, "acceptance": acc,
            "fast_share": fast, "median_wrong_s": t_wrong, "median_right_s": t_right}


def by_user(rs):
    out = {}
    for r in rs:
        out.setdefault(r.user_pseudo, []).append(r)
    return out
