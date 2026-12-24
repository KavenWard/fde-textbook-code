# hezhong_ops/evals/judge_calib.py（裁判校正，示意）
MIN_GAP = 0.5   # 区分力下限，示意取值，实际应结合置信区间设定

def corrected_pass_rate(q: float, tpr: float, tnr: float) -> float:
    """由裁判看到的通过比例q，估计系统的真实通过率。"""
    gap = tpr + tnr - 1
    if gap < MIN_GAP:
        raise ValueError("裁判区分力不足，先改进裁判，不做校正")
    p = (q + tnr - 1) / gap
    return min(1.0, max(0.0, p))   # 截断到[0, 1]

# 例：q=0.70, tpr=0.90, tnr=0.80  ->  约0.714
# TPR、TNR本身有抽样误差，报告时把区间端点也代入，给出范围
