import numpy as np
import statsmodels.api as sm

def fit_its(y, t0, period=12):
    """y为等间隔指标序列；t0为上线后第一个观测点的序号（从0起）。"""
    t = np.arange(len(y))
    post = (t >= t0).astype(float)
    X = np.column_stack([
        np.ones(len(y)),                 # 基线水平
        t,                               # 上线前趋势
        post,                            # 水平变化
        (t - t0) * post,                 # 斜率变化，这里用t-t0，不能用t
        np.sin(2 * np.pi * t / period),  # 季节项
        np.cos(2 * np.pi * t / period),
    ])
    res = sm.OLS(y, X).fit()
    r1 = np.corrcoef(res.resid[:-1], res.resid[1:])[0, 1]  # 残差的一阶自相关
    return res, r1
