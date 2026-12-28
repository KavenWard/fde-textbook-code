"""嵌入与生成的替身。它们不是语言模型，只用来让链路、校验和评估脚本在离线环境跑通；
由此得到的指标不代表任何真实模型的效果。接入真实模型时替换这两个函数。"""
import hashlib

import numpy as np

from .lexical import tokens

DIM = 512


def embed(texts):
    """字词片段哈希向量。与词法检索共用切分，因此不具备语义改述能力。"""
    out = np.zeros((len(texts), DIM))
    for i, text in enumerate(texts):
        for t in tokens(text):
            h = int(hashlib.md5(t.encode()).hexdigest(), 16)
            out[i, h % DIM] += 1.0
        out[i, 0] += 1e-6           # 避免空文本产生零向量
    return out


def generate(question, hits, conflict):
    """抽取式替身：原样摘录块正文作为断言，不改写、不归纳。"""
    claims = []
    for cid, rec in hits:
        body = rec["text"].split("\n", 1)[-1].strip()
        claims.append({"text": body, "cites": [cid], "quote": body})
    status = "conflict" if conflict else "answered" if claims else "insufficient"
    return {"status": status, "claims": claims, "handoff": status != "answered"}
