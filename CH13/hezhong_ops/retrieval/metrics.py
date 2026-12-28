# 正文代码块13-12　检索指标
import math

def hit(ranked, gold, k):
    return int(any(c in gold for c in ranked[:k]))

def recall(ranked, gold, k):
    return len(gold & set(ranked[:k])) / len(gold)

def all_evidence(ranked, gold, k):
    return int(gold <= set(ranked[:k]))

def rr(ranked, gold):
    return next((1 / i for i, c in enumerate(ranked, 1) if c in gold), 0.0)

def ndcg(ranked, gold, k):
    """二值相关度；折损为1/log2(位置+1)，理想排序把全部金标准块排在最前。"""
    dcg = sum(1 / math.log2(i + 1) for i, c in enumerate(ranked[:k], 1) if c in gold)
    ideal = sum(1 / math.log2(i + 1) for i in range(1, min(len(gold), k) + 1))
    return dcg / ideal

def mean_metrics(runs, k):
    """runs：[(排序列表, 金标准块集合)]；金标准为空的不可答问题不在此计算。"""
    runs = [(r, g) for r, g in runs if g]
    f = {"hit": lambda r, g: hit(r, g, k), "recall": lambda r, g: recall(r, g, k),
         "all_evidence": lambda r, g: all_evidence(r, g, k),
         "mrr": rr, "ndcg": lambda r, g: ndcg(r, g, k)}
    return {n: (sum(fn(r, g) for r, g in runs) / len(runs) if runs else None)
            for n, fn in f.items()}
