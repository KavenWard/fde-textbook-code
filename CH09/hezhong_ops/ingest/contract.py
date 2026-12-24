"""数据契约检查：读取契约文件，对一份导出逐条款检查并按条款报告。

条款分两级：error 表示违反后该行不应进入下游，warn 表示接收但标记。
违反条款的行如何分流（接收、隔离、拒收）属于导入规则，不在本模块内处理。
"""
import csv
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

import yaml


@dataclass
class ClauseResult:
    clause: str
    field: str
    rule: str
    severity: str
    population: int
    failed: int
    samples: list = field(default_factory=list)
    rows: list = field(default_factory=list)     # 不满足条款的行序号（从0起），供导入时逐行分类
    kind: str = "row"                            # row：逐行条款；set：整份导出上的条款（如唯一性）


def load_contract(path):
    with open(path, encoding="utf-8") as f:
        return yaml.safe_load(f)


def read_rows(path):
    with open(path, encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    return rows


def check_header(contract, header):
    """结构检查：契约中声明的字段必须都在导出里；导出里多出的列单独列出。"""
    declared = [f["name"] for f in contract["fields"]]
    return {"missing": [c for c in declared if c not in header],
            "extra": [c for c in header if c not in declared]}


def _ts(s, fmt):
    try:
        return datetime.strptime(s, fmt)
    except ValueError:
        return None


def _res(cid, fld, rule, sev, rows, applies, ok, key="ticket_id"):
    idx = [i for i, r in enumerate(rows) if applies(r)]
    bad = [i for i in idx if not ok(rows[i])]
    return ClauseResult(cid, fld, rule, sev, len(idx), len(bad), [rows[i][key] for i in bad[:3]], rows=bad)


def check_rows(contract, rows):
    """逐条款检查，返回按条款排列的结果。条款编号按字段顺序生成。"""
    out, n = [], 0

    def nid():
        nonlocal n
        n += 1
        return f"C{n:02d}"

    for f in contract["fields"]:
        name = f["name"]
        fmt = f.get("format")
        if f.get("key"):
            pass
        if f.get("required") or f.get("key"):
            out.append(_res(nid(), name, f"{name}不为空", "error", rows,
                            lambda r: True, lambda r, name=name: r[name] != ""))
        if f["type"] == "timestamp":
            out.append(_res(nid(), name, f"{name}为{fmt}格式的时间", "error", rows,
                            lambda r, name=name: r[name] != "", lambda r, name=name, fmt=fmt: _ts(r[name], fmt) is not None))
        if "pattern" in f:
            rx = re.compile(f["pattern"])
            out.append(_res(nid(), name, f"{name}符合约定写法", f.get("pattern_severity", "error"), rows,
                            lambda r, name=name: r[name] != "", lambda r, name=name, rx=rx: bool(rx.match(r[name]))))
        if "allowed" in f:
            allowed, legacy = set(f["allowed"]), set(f.get("legacy", []))
            out.append(_res(nid(), name, f"{name}属于允许取值", "error", rows,
                            lambda r, name=name: r[name] != "",
                            lambda r, name=name: r[name] in allowed or r[name] in legacy))
            if legacy:
                out.append(_res(nid(), name, f"{name}不使用已停用的旧取值", "warn", rows,
                                lambda r, name=name: r[name] != "", lambda r, name=name: r[name] not in legacy))
        if "required_when" in f:
            cond = f["required_when"]
            out.append(_res(nid(), name, f"{cond['field']}为{'或'.join(cond['in'])}时{name}不为空", "error", rows,
                            lambda r, cond=cond: r[cond["field"]] in cond["in"], lambda r, name=name: r[name] != ""))
        if "not_before" in f:
            other = f["not_before"]
            fm = f.get("format")
            out.append(_res(nid(), name, f"{name}不早于{other}", "error", rows,
                            lambda r, name=name, other=other, fm=fm: _ts(r[name], fm) and _ts(r[other], fm),
                            lambda r, name=name, other=other, fm=fm: _ts(r[name], fm) >= _ts(r[other], fm)))
    for q in contract.get("quality", []):
        if q["rule"] == "unique":
            fld = q["field"]
            counts = {}
            for r in rows:
                counts[r[fld]] = counts.get(r[fld], 0) + 1
            dup = {k for k, v in counts.items() if v > 1}
            out.append(ClauseResult(nid(), fld, f"{fld}在导出中只出现一次", "error", len(rows),
                                    sum(1 for r in rows if r[fld] in dup), sorted(dup)[:3],
                                    rows=[i for i, r in enumerate(rows) if r[fld] in dup], kind="set"))
    return out


def summarize(results):
    """按严重程度汇总：返回 {'error': (条款数, 未满足行次), 'warn': (...)}。"""
    s = {}
    for r in results:
        c, f = s.get(r.severity, (0, 0))
        s[r.severity] = (c + (1 if r.failed else 0), f + r.failed)
    return s


if __name__ == "__main__":
    import sys
    here = Path(__file__).resolve().parent
    ct = load_contract(here / "contracts" / "trouble_tickets_export.yaml")
    rows = read_rows(Path(sys.argv[1]) / "trouble_tickets.csv")
    print(check_header(ct, list(rows[0].keys())))
    for r in check_rows(ct, rows):
        print(f"{r.clause} {r.field:10s} {r.severity:5s} 参加{r.population:>5,} 不满足{r.failed:>4,}  {r.rule}")
    print(summarize(check_rows(ct, rows)))
