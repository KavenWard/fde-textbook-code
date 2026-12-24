"""契约变更的兼容性判断：比较新旧两版契约，列出每处变更的影响，并给出至少应升的版本位。

兼容性从两个方向看：
  旧程序读新导出（read_new）：按旧契约写成的下游程序，读到新导出后能否继续正确工作；
  新程序读旧导出（read_old）：按新契约写成的程序，回读历史导出时能否继续正确工作。
版本号写作 主.次.修订。不兼容的变更升主版本，兼容但需通知的升次版本，只改说明升修订。
这套判断是本书给出的做法，不是某个标准的规定。
"""
from dataclasses import dataclass

ORDER = {"patch": 0, "minor": 1, "major": 2}


@dataclass
class Change:
    kind: str
    field: str
    read_new: str      # 旧程序读新导出：可以 / 有条件 / 不可以
    read_old: str      # 新程序读旧导出
    bump: str          # patch / minor / major
    note: str = ""


def _fields(contract):
    return {f["name"]: f for f in contract["fields"]}


def diff(old, new):
    o, n = _fields(old), _fields(new)
    out = []
    for name in n.keys() - o.keys():
        if n[name].get("required") or n[name].get("key"):
            out.append(Change("新增必填字段", name, "可以", "不可以", "major",
                              "历史导出没有该字段，不再满足新契约；需回填，或限定新契约的适用起始日期"))
        else:
            out.append(Change("新增可选字段", name, "可以", "可以", "minor",
                              "前提是下游按列名读取；仍需通知下游"))
    for name in o.keys() - n.keys():
        out.append(Change("删除字段", name, "不可以", "可以", "major", "先标记弃用并保留过渡期，再删除"))
    for name in o.keys() & n.keys():
        a, b = o[name], n[name]
        if a["type"] != b["type"] or a.get("format") != b.get("format"):
            out.append(Change("改变类型或写法", name, "不可以", "不可以", "major"))
        if set(b.get("allowed", [])) - set(a.get("allowed", [])):
            out.append(Change("增加允许取值", name, "有条件", "可以", "minor",
                              "下游程序若对未知取值没有处理，会出错"))
        if set(a.get("allowed", [])) - set(b.get("allowed", [])):
            out.append(Change("删除允许取值", name, "可以", "不可以", "major", "历史导出可能含有被删除的取值"))
        if not a.get("required") and b.get("required"):
            out.append(Change("字段由可选改为必填", name, "可以", "不可以", "major", "历史导出可能存在空值"))
        if a.get("pattern") != b.get("pattern"):
            out.append(Change("改变写法约束", name, "有条件", "有条件", "major", "需人工判断是放宽还是收紧"))
        if a.get("meaning") != b.get("meaning"):
            if b.get("meaning_changed"):
                out.append(Change("改变字段含义", name, "不可以", "不可以", "major",
                                  "名称和类型不变，检查工具发现不了；须通知口径的认定人"))
            else:
                out.append(Change("改说明文字", name, "可以", "可以", "patch", "作者声明含义未变"))
    return sorted(out, key=lambda c: (-ORDER[c.bump], c.field, c.kind))


def parse_version(v):
    a, b, c = (int(x) for x in str(v).split("."))
    return a, b, c


def required_bump(changes):
    return max((c.bump for c in changes), key=lambda b: ORDER[b], default=None)


def check_version(old, new):
    """新版本号是否至少达到变更要求的位数。返回 (是否通过, 说明)。"""
    changes = diff(old, new)
    need = required_bump(changes)
    if need is None:
        return True, "无结构变更"
    o, n = parse_version(old["version"]), parse_version(new["version"])
    got = "major" if n[0] > o[0] else "minor" if (n[0] == o[0] and n[1] > o[1]) else \
          "patch" if (n[:2] == o[:2] and n[2] > o[2]) else None
    if got is None:
        return False, f"版本号未升高，至少应升{need}"
    return ORDER[got] >= ORDER[need], f"变更要求至少升{need}，实际升{got}"
