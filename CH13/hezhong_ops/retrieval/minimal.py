# 正文代码块13-1　最小检索增强链路
import numpy as np

def chunk(text, size=300, overlap=50):
    if not 0 <= overlap < size: raise ValueError("切块参数不合法")
    if not text: return []
    step = size - overlap
    return [text[i:i + size] for i in range(0, max(len(text) - overlap, 1), step)]

def build_index(docs, embed):
    rows = [(d["id"], i, c) for d in docs for i, c in enumerate(chunk(d["text"]))]
    if not rows: raise ValueError("没有可入库的文本块")
    vecs = np.asarray(embed([c for _, _, c in rows]), dtype=float)
    if not np.isfinite(vecs).all() or np.any(np.linalg.norm(vecs, axis=1) == 0):
        raise ValueError("嵌入向量含非有限值或零向量")
    return rows, vecs / np.linalg.norm(vecs, axis=1, keepdims=True)

def retrieve(question, rows, vecs, embed, k=3):
    q = np.asarray(embed([question])[0], dtype=float)
    if not np.isfinite(q).all() or np.linalg.norm(q) == 0: raise ValueError("查询向量无效")
    scores = vecs @ (q / np.linalg.norm(q))
    return [(rows[i], float(scores[i])) for i in np.argsort(-scores)[:k]]

def answer(question, rows, vecs, embed, llm, k=3):
    hits = retrieve(question, rows, vecs, embed, k)
    context = "\n".join(f"[{n}] {row[2]}" for n, (row, _) in enumerate(hits, 1))
    prompt = ("只依据下列资料回答，句末用[编号]标注出处；资料不足则答“无法回答”。\n"
              f"资料：\n{context}\n问题：{question}")
    cites = [(n, row[0], row[1], score) for n, (row, score) in enumerate(hits, 1)]
    return llm(prompt), cites
