# 正文代码块13-6　倒数排名融合与混合检索
import numpy as np

def rrf(rankings, k=60):
    """rankings：若干个按相关度降序排列的标识列表；返回（标识，融合得分）列表。"""
    score = {}
    for ranking in rankings:
        for rank, doc in enumerate(ranking, 1):
            score[doc] = score.get(doc, 0.0) + 1.0 / (k + rank)
    return sorted(score.items(), key=lambda x: -x[1])

def top(scores, ids, n):
    """从候选编号ids中按得分取前n个编号。"""
    return [ids[i] for i in np.argsort(-np.asarray(scores))[:n]]

def search(q, store, embed, allow, rerank=None, n=30, k=5):
    ids = [i for i, m in enumerate(store["meta"]) if allow(m)]  # 先过滤
    if not ids: return []
    qv = np.asarray(embed([q])[0], dtype=float)
    if not np.isfinite(qv).all() or np.linalg.norm(qv) == 0: raise ValueError("查询向量无效")
    sims = store["vecs"][ids] @ (qv / np.linalg.norm(qv))
    dense = top(sims, ids, n)  # 稠密通道
    lex_all = store["bm25"].scores(q)
    lex_ids = [i for i in ids if lex_all[i] > 0]
    lex = top([lex_all[i] for i in lex_ids], lex_ids, n)  # 不把零匹配候选计入词法排名
    fused = [d for d, _ in rrf([dense, lex])][:n]  # 按名次融合
    if rerank:  # 可选重排
        fused.sort(key=lambda d: -rerank(q, store["texts"][d]))
    return fused[:k]
