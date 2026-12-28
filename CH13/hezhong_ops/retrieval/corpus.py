"""读取合成手册与登记表，按内容类型切块（13.2）。一个小节为一个条目，警告与步骤不拆开。"""
import re
from pathlib import Path

import yaml

from .chunk_record import ChunkRecord, check

DATA = Path(__file__).resolve().parents[2] / "data"


def load(data=DATA):
    data = Path(data)
    read = lambda n: yaml.safe_load((data / n).read_text(encoding="utf-8"))
    docs = {r["doc_id"]: (data / "docs" / f'{r["doc_id"]}.md').read_text(encoding="utf-8")
            for r in read("registry.yaml")}
    return {r["doc_id"]: r for r in read("registry.yaml")}, docs, read("config.yaml")


def split(rec, source):
    """按“## 类型 标题”切分，返回ChunkRecord列表；区间指向原文。"""
    heads = list(re.finditer(r"^## (\S+) (.+)$", source, re.M))
    out = []
    for i, m in enumerate(heads):
        end = heads[i + 1].start() if i + 1 < len(heads) else len(source)
        out.append(ChunkRecord(rec["doc_id"], rec["version"], rec["scope"], rec["status"],
                               rec["label"], m.start(), end, m.group(2).strip(),
                               source[m.start():end].strip()))
    return out


def ingest(registry, docs, holdout):
    """入库校验（代码块13-2）。返回（通过的块，隔离记录）。
    已撤回等状态的文档整份不入索引；另做区间覆盖对账的最简检查。"""
    ok, quarantine = [], []
    for doc_id, source in docs.items():
        chunks = split(registry[doc_id], source)
        if not chunks:
            quarantine.append((doc_id, None, ["没有切出任何块"]))
        for c in chunks:
            why = check(c, holdout, len(source))
            if why:
                quarantine.append((doc_id, c.title_path, why))
            else:
                ok.append(c)
    return ok, quarantine
