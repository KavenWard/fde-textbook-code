from math import sqrt, ceil
from scipy.stats import norm

def n_per_group(p1, p2, alpha=0.05, power=0.80):
    """两比例比较，每组所需样本量（等量分组、双侧、正态近似）"""
    za, zb = norm.ppf(1 - alpha / 2), norm.ppf(power)
    pbar = (p1 + p2) / 2
    num = (za * sqrt(2 * pbar * (1 - pbar))
           + zb * sqrt(p1 * (1 - p1) + p2 * (1 - p2))) ** 2
    return num / (p1 - p2) ** 2

def design_effect(m, rho):
    return 1 + (m - 1) * rho

n1 = n_per_group(0.15, 0.08)                 # 全员使用
n2 = n_per_group(0.15, 0.15 - 0.07 * 0.6)    # 六成实际使用，效应按比例稀释
print(ceil(n1), ceil(n2), design_effect(20, 0.05))
