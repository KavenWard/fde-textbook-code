# 正文代码块14-2
from math import log2

# 各字段各档位的 (m, u)，数值为示意；“缺失”档m=u，不提供证据
LEVELS = {
    "编号": {"一致": (0.80, 0.001), "不一致": (0.05, 0.849), "缺失": (0.15, 0.15)},
    "名称": {"相似": (0.75, 0.01),  "不相似": (0.20, 0.94),  "缺失": (0.05, 0.05)},
    "坐标": {"200米内": (0.80, 0.002), "200米外": (0.10, 0.898), "缺失": (0.10, 0.10)},
    "站型": {"一致": (0.97, 0.40),  "不一致": (0.03, 0.60)},
}
PRIOR = 1 / 20            # 分块后候选对中真匹配的比例（示意）


def weight(field, level):
    m, u = LEVELS[field][level]
    return log2(m / u)


def total_weight(pair: dict, prior=PRIOR):
    return log2(prior / (1 - prior)) + sum(weight(f, l) for f, l in pair.items())


def probability(w):
    return 2 ** w / (1 + 2 ** w)


def decide(w, accept=0.99, reject=0.10):
    p = probability(w)
    return "接受" if p >= accept else "拒绝" if p <= reject else "复核"
