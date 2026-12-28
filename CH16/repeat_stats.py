from math import comb, sqrt
 
 
def pass_hat_k(n, c, k):
    """n次运行中c次成功，估计k次独立运行全部成功的概率"""
    return comb(c, k) / comb(n, k) if n >= k else float("nan")
 
 
def wilson(c, n, z=1.96):
    """成功比例的Wilson区间"""
    p = c / n
    mid = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    half /= 1 + z * z / n
    return mid - half, mid + half
 
 
def zero_event_upper(n, alpha=0.05):
    """n次运行零事件时，真实发生率的单侧上界"""
    return 1 - alpha ** (1 / n)
