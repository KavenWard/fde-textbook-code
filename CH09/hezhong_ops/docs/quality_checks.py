"""质量检查：把约束写成声明，运行后按来源、按字段报告。

每项检查包含：编号、来源、字段、质量维度、约束说明、适用范围（哪些行参加检查）、
判定函数（哪些行满足约束）。报告给出参加检查的行数、不满足的行数、满足比例和样例，
不把各项结果合成一个总分。
"""
import csv
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable

STATUS_ALLOWED = {"新建", "处理中", "已解决", "已关闭"}      # 当前允许的状态取值
STATUS_CLOSED_LIKE = {"已关闭", "已完成"}                    # 应当有关闭时间的取值（含旧值）
STD_SITE = re.compile(r"^HZ-S-[ESWN]-\d{4}$")
NE_FORM = re.compile(r"^NE-(BBU|RRU|TRN|PWR|ACU|MWX)-\d{6}$")
SHORT_SITE = re.compile(r"^([ESWN])(\d{1,4})$")
LONG_SITE = re.compile(r"^(东|南|西|北)区(\d{1,4})站$")
AREA_BY_CN = {"东": "E", "南": "S", "西": "W", "北": "N"}
AREA_RANGE = {"E": (1, 200), "S": (201, 400), "W": (401, 600), "N": (601, 800)}


@dataclass
class Check:
    cid: str
    source: str
    field: str
    dimension: str
    rule: str
    applies: Callable[[dict, dict], bool]
    ok: Callable[[dict, dict], bool]
    key: str = ""          # 样例中显示的行标识字段


@dataclass
class UniqueCheck:
    cid: str
    source: str
    field: str
    rule: str
    key: str
    dimension: str = "唯一性"


@dataclass
class Result:
    cid: str
    source: str
    field: str
    dimension: str
    rule: str
    population: int
    failed: int
    samples: list = field(default_factory=list)
    extra: str = ""

    @property
    def ratio(self):
        return (self.population - self.failed) / self.population if self.population else None


def read(path):
    with open(path, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def parse_dt(s):
    return datetime.strptime(s, "%Y-%m-%d %H:%M")


def site_candidate(ref):
    """按字面把非标准写法推成候选的标准编号；只是候选，不是确认的对应关系。"""
    m = SHORT_SITE.match(ref)
    if m:
        area, n = m.group(1), int(m.group(2))
    else:
        m = LONG_SITE.match(ref)
        if not m:
            return None
        area, n = AREA_BY_CN[m.group(1)], int(m.group(2))
    return f"HZ-S-{area}-{n:04d}"


def build_context(data):
    ctx = {
        "sites": {r["site_id"] for r in data["sites"]},
        "ne_ids": {r["ne_id"] for r in data["network_elements"]},
        "active_types": {r["type_code"] for r in data["element_types"] if r["active"] == "1"},
    }
    return ctx


CHECKS = [
    Check("T01", "故障工单", "开单时间", "完整性", "开单时间不为空",
          lambda r, c: True, lambda r, c: r["opened_at"] != "", "ticket_id"),
    Check("T02", "故障工单", "站点引用", "完整性", "站点引用不为空",
          lambda r, c: True, lambda r, c: r["site_ref"] != "", "ticket_id"),
    Check("T03", "故障工单", "状态", "完整性", "状态不为空",
          lambda r, c: True, lambda r, c: r["status"] != "", "ticket_id"),
    Check("T04", "故障工单", "关闭时间", "完整性", "状态为已关闭或已完成时，关闭时间不为空",
          lambda r, c: r["status"] in STATUS_CLOSED_LIKE, lambda r, c: r["closed_at"] != "", "ticket_id"),
    Check("T05", "故障工单", "状态", "有效性", "状态取值属于当前允许的集合",
          lambda r, c: r["status"] != "", lambda r, c: r["status"] in STATUS_ALLOWED, "ticket_id"),
    Check("T06", "故障工单", "网元编号", "有效性", "网元编号符合NE-类型-六位序号的写法",
          lambda r, c: True, lambda r, c: bool(NE_FORM.match(r["ne_id"])), "ticket_id"),
    Check("T07", "故障工单", "站点引用", "有效性", "站点引用符合标准写法HZ-S-区域码-四位序号",
          lambda r, c: r["site_ref"] != "", lambda r, c: bool(STD_SITE.match(r["site_ref"])), "ticket_id"),
    Check("T08", "故障工单", "关闭时间", "一致性", "关闭时间不早于开单时间",
          lambda r, c: r["closed_at"] != "" and r["opened_at"] != "",
          lambda r, c: parse_dt(r["closed_at"]) >= parse_dt(r["opened_at"]), "ticket_id"),
    Check("T09", "故障工单", "网元编号", "一致性", "写法合规的网元编号在资源台账中存在",
          lambda r, c: bool(NE_FORM.match(r["ne_id"])), lambda r, c: r["ne_id"] in c["ne_ids"], "ticket_id"),
    Check("L01", "资源台账·网元", "站点编号", "完整性", "网元所属站点编号不为空",
          lambda r, c: True, lambda r, c: r["site_id"] != "", "ne_id"),
    Check("L02", "资源台账·网元", "网元类型", "有效性", "网元类型属于在用类型",
          lambda r, c: True, lambda r, c: r["type_code"] in c["active_types"], "ne_id"),
]

UNIQUES = [
    UniqueCheck("T10", "故障工单", "工单编号", "工单编号在导出中只出现一次", "ticket_id"),
    UniqueCheck("L03", "资源台账·网元", "网元编号", "网元编号只出现一次", "ne_id"),
    UniqueCheck("L04", "资源台账·站点", "站点编号", "站点编号只出现一次", "site_id"),
]


def run_check(chk, rows, ctx):
    pop = [r for r in rows if chk.applies(r, ctx)]
    bad = [r for r in pop if not chk.ok(r, ctx)]
    return Result(chk.cid, chk.source, chk.field, chk.dimension, chk.rule, len(pop), len(bad),
                  [r[chk.key] for r in bad[:3]])


def run_unique(chk, rows):
    cnt = Counter(r[chk.key] for r in rows)
    dup = [k for k, n in cnt.items() if n > 1]
    involved = sum(cnt[k] for k in dup)
    # 参加检查的是行数；不满足的是重复编号涉及的行数
    res = Result(chk.cid, chk.source, chk.field, chk.dimension, chk.rule, len(rows), involved, dup[:3])
    res.extra = f"重复编号{len(dup)}个"
    return res


def classify_site_refs(tickets, ctx):
    """站点引用的写法登记：写法、行数，以及能否在台账中找到（标准写法直接找，其余按字面推候选）。"""
    out = Counter()
    for r in tickets:
        ref = r["site_ref"]
        if ref == "":
            out[("空", "无法关联")] += 1
        elif STD_SITE.match(ref):
            out[("标准写法", "可直接关联" if ref in ctx["sites"] else "无法关联")] += 1
        else:
            kind = "区域字母加序号" if SHORT_SITE.match(ref) else ("区名加序号加站" if LONG_SITE.match(ref) else "无法识别")
            cand = site_candidate(ref)
            if cand is None:
                out[(kind, "无法关联")] += 1
            else:
                area = cand.split("-")[2]
                n = int(cand.split("-")[3])
                lo, hi = AREA_RANGE[area]
                out[(kind, "候选可关联" if cand in ctx["sites"] else "无法关联")] += 1
    return out


def duplicate_profile(rows, key):
    """重复编号的分类：两行内容完全相同，或编号相同而内容不同。分类后的处理见导入规则。"""
    groups = {}
    for r in rows:
        groups.setdefault(r[key], []).append(tuple(sorted(r.items())))
    dup = {k: v for k, v in groups.items() if len(v) > 1}
    same = sum(1 for v in dup.values() if len(set(v)) == 1)
    return len(dup), same, len(dup) - same


def status_profile(tickets):
    c = Counter(r["status"] if r["status"] else "（空）" for r in tickets)
    return c


def load(dirpath):
    d = Path(dirpath)
    return {k: read(d / f"{k}.csv") for k in ("sites", "element_types", "network_elements", "trouble_tickets")}


def run_all(dirpath):
    data = load(dirpath)
    ctx = build_context(data)
    src = {"故障工单": data["trouble_tickets"], "资源台账·网元": data["network_elements"], "资源台账·站点": data["sites"]}
    results = []
    for chk in CHECKS:
        results.append(run_check(chk, src[chk.source], ctx))
    for chk in UNIQUES:
        results.append(run_unique(chk, src[chk.source]))
    order = {c.cid: i for i, c in enumerate(CHECKS + UNIQUES)}
    results.sort(key=lambda r: (r.source != "故障工单", r.source, r.cid))
    return data, ctx, results


def report_markdown(results):
    lines = ["| 编号 | 来源 | 字段 | 维度 | 约束 | 参加检查 | 不满足 | 满足比例 | 样例 |", "|---|---|---|---|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| {r.cid} | {r.source} | {r.field} | {r.dimension} | {r.rule} | {r.population} | {r.failed} | "
                     f"{r.ratio:.4f} | {'、'.join(r.samples)} {r.extra} |")
    return "\n".join(lines)


if __name__ == "__main__":
    import sys
    d = sys.argv[1] if len(sys.argv) > 1 else "data/synth_export"
    data, ctx, res = run_all(d)
    print(report_markdown(res))
    print()
    print("站点引用登记", dict(classify_site_refs(data["trouble_tickets"], ctx)))
    print("重复分类（编号数，完全相同，内容不同）", duplicate_profile(data["trouble_tickets"], "ticket_id"))
    print("状态分布", dict(status_profile(data["trouble_tickets"])))
    tot_p = sum(r.population for r in res)
    tot_f = sum(r.failed for r in res)
    print("合并", tot_p, tot_f, 1 - tot_f / tot_p)
