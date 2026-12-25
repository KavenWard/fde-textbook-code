"""统计小工具（示意）：Wilson区间、零失败上界、门槛判定所需的最少通过数。"""
from math import comb, sqrt

Z95 = 1.96  # 95%置信区间


def wilson(k: int, n: int, z: float = Z95) -> tuple[float, float]:
    """通过k条、共n条时，通过率的Wilson区间。"""
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def zero_upper(n: int, alpha: float = 0.05) -> float:
    """n条样本一次失败都没有时，失败率的精确上界（约3/n）。"""
    return 1 - alpha ** (1 / n)


def min_passes(n: int, bound: float, z: float = Z95):
    """使Wilson下界不低于bound所需的最少通过数；做不到返回None。"""
    for k in range(n + 1):
        if wilson(k, n, z)[0] >= bound:
            return k
    return None


def prob_at_least(n: int, k_min, p: float) -> float:
    """真实通过率为p时，n条样本里至少通过k_min条的概率。"""
    if k_min is None:
        return 0.0
    return sum(comb(n, j) * p**j * (1 - p) ** (n - j) for j in range(k_min, n + 1))


def answer_threshold(c_handoff: float, c_error: float) -> float:
    """作答的最低把握：把握高于它，作答的期望代价才低于转人工。"""
    return max(0.0, 1 - c_handoff / c_error)
