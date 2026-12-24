"""合成的流程步骤日志（示意）：改造前为人工逐张核对，改造后为系统汇总、并行查询、人工确认与例外处理。"""
import random

from .process import Step


def _d(rng, median_s, sigma=0.35):
    return rng.lognormvariate(__import__("math").log(median_s), sigma)


def before(seed=5, n=60):
    rng, out = random.Random(seed), []
    for i in range(n):
        t, tid = rng.uniform(600, 3000), f"b{i:03d}"            # 等值班主管开始处理
        for name, med in (("查备件库存", 120), ("查预留记录", 90), ("核对合同时限", 120), ("填写核对清单", 60)):
            d = _d(rng, med)
            out.append(Step(tid, name, "人", "work", t, t + d)); t += d
        if rng.random() < 0.12:                                  # 外场班组长返问，重新核对
            d = _d(rng, 180)
            out.append(Step(tid, "返问后重新核对", "人", "rework", t + 300, t + 300 + d)); t += 300 + d
        t += rng.uniform(300, 900)                               # 等待汇总后统一发送
        out.append(Step(tid, "发送清单", "人", "work", t, t + 20))
    return out


def after(seed=6, n=60):
    rng, out = random.Random(seed), []
    for i in range(n):
        tid, t = f"a{i:03d}", 0.0
        out.append(Step(tid, "接单时检查合同时限", "系统", "work", 0, 3))
        out.append(Step(tid, "查备件库存", "系统", "work", 3, 11))       # 并行
        out.append(Step(tid, "查预留记录", "系统", "work", 3, 9))
        t = 11 + rng.uniform(60, 600)                            # 等待值班主管确认
        if rng.random() < 0.15:
            d1, d2 = _d(rng, 150), _d(rng, 90)
            out.append(Step(tid, "例外查证", "人", "work", t, t + d2)); t += d2
            out.append(Step(tid, "例外处理", "人", "work", t, t + d1)); t += d1
        else:
            d = _d(rng, 25)
            out.append(Step(tid, "确认建议", "人", "work", t, t + d)); t += d
        if rng.random() < 0.04:
            d = _d(rng, 120)
            out.append(Step(tid, "返问后重新核对", "人", "rework", t + 300, t + 300 + d)); t += 300 + d
        out.append(Step(tid, "生成并发送清单", "系统", "work", t, t + 2))
    return out
