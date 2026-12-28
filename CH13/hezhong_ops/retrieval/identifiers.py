"""标识规范化（13.3）：只用于检索一侧，不改动入库原文；规范化后必须做冲突检查。"""
import re

ID = re.compile(r"(?<![A-Za-z0-9])[A-Za-z]{2,5}[-－ ]?\d{3,5}(?![A-Za-z0-9])")


def key(s):
    return re.sub(r"[-－\s]", "", s).upper()


def build_map(texts):
    """收集语料中的标识，返回（键到规范写法，冲突列表）。冲突应为空。"""
    forms = {}
    for t in texts:
        for m in ID.findall(t):
            forms.setdefault(key(m), set()).add(m)
    clashes = sorted(k for k, v in forms.items() if len(v) > 1)
    return {k: sorted(v)[0] for k, v in forms.items()}, clashes


def extract(question, mapping):
    """返回（改写后的查询，找到的标识，语料中不存在的标识）。"""
    found, unknown = [], []
    for raw in ID.findall(question):
        canon = mapping.get(key(raw))
        if canon:
            found.append(canon)
            question = question.replace(raw, canon)
        else:
            unknown.append(raw)
    return question, found, unknown
