# 正文代码块13-4　字符二元组与标识整体保留的BM25
import math, re
from collections import Counter
grams = lambda s: [s[i:i + 2] for i in range(max(len(s) - 1, 1))]   # 汉字串的二元组

def tokens(text):
    out = []
    for m in re.finditer(r"[A-Za-z0-9]+(?:[_\-.][A-Za-z0-9]+)*|[一-鿿]+", text):
        s = m.group()
        out += [s.lower()] if s[0].isascii() else grams(s)    # 标识整体保留
    return out

class BM25:
    def __init__(self, texts, k1=1.2, b=0.75):
        self.docs = [Counter(tokens(t)) for t in texts]
        self.len = [sum(d.values()) for d in self.docs]
        self.n, self.k1, self.b = len(texts), k1, b
        self.avg = sum(self.len) / self.n if self.n else 0.0
        self.df = Counter(t for d in self.docs for t in d)

    def scores(self, query):
        res = [0.0] * self.n
        for t in set(tokens(query)):
            idf = math.log(1 + (self.n - self.df[t] + 0.5) / (self.df[t] + 0.5))
            for i, d in enumerate(self.docs):
                f = d.get(t, 0)
                if f:
                    ln = self.len[i] / self.avg
                    norm = f + self.k1 * (1 - self.b + self.b * ln)
                    res[i] += idf * f * (self.k1 + 1) / norm
        return res
