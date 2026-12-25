# hezhong_ops/evals/stats.py（示意）：Wilson区间、零出现上界、配对符号检验
from math import comb, sqrt


def wilson(k, n, z=1.96):
    if n == 0:
        return 0.0, 1.0
    p, z2 = k / n, z * z
    centre = (p + z2 / (2 * n)) / (1 + z2 / n)
    half = z * sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / (1 + z2 / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def zero_upper(n, conf=0.95):
    """n条样本零出现时，发生率的单侧置信上界。"""
    return 1 - (1 - conf) ** (1 / n) if n else 1.0


def sign_test(b, c):
    """只看结论不同的样本：旧错新对b条、旧对新错c条，返回双侧p值。"""
    n = b + c
    if n == 0:
        return 1.0
    return min(1.0, 2 * sum(comb(n, i) for i in range(min(b, c) + 1)) / 2 ** n)
