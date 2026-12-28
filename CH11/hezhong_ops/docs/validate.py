"""依据核对与四层校验（11.4.4）。任一问题都使字段转人工。"""
import csv
import re

from .normalize import iso_date, minutes, squeeze


def load_ledger(path):
    out = {}
    with open(path, encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out.setdefault(row["kind"], set()).add(row["id"])
    return out


def grounded(doc, fld):
    """原文片段确在所引元素中，且规范化值能由原文片段推出。"""
    if fld.status != "present":
        return True
    if not fld.source:
        return False
    element = doc.by_id(fld.source[0].element_id)
    if element is None or squeeze(fld.raw_text).replace(" ", "") not in squeeze(element.text).replace(" ", ""):
        return False
    v = fld.value
    if isinstance(v, str):
        return v == fld.raw_text
    if hasattr(v, "isoformat"):
        return iso_date(fld.raw_text) == v
    raw = fld.raw_text.replace(" ", "")
    if isinstance(v, int) and minutes(raw) is not None:
        return minutes(raw) == v
    return float(raw) == float(v)


FORMAT = {"contract_no": r"HZ-WB-\d{4}-\d{3}", "ticket_id": r"TT-\d{10}",
          "part_no": r"P-\d{5}", "site_ref": r"HZ-S-[A-Z]-\d{4}"}
RANGE = {"蓄电池电压": (40.0, 60.0), "机房温度": (-20.0, 60.0), "接地电阻": (0.0, 10.0)}
LEDGER_KEY = {"contract_no": "contract", "ticket_id": "ticket", "part_no": "part"}


def validate(doc, fields, ledger):
    """返回[(字段名, 层, 说明)]。"""
    bad = []
    for name, f in fields.items():
        if f.status == "unrecognized":
            bad.append((name, "缺失", "未识别"))
            continue
        if f.status != "present":
            continue
        if not grounded(doc, f):
            bad.append((name, "依据", "依据核对不通过"))
        if name in FORMAT and not re.fullmatch(FORMAT[name], f.value):     # 第一层 格式与类型
            bad.append((name, "格式", "格式不符"))
        if name.startswith("tiers.") and not 15 <= f.value <= 2880:        # 第二层 范围与枚举
            bad.append((name, "范围", "超出合理范围"))
        if name.startswith("items."):
            lo, hi = RANGE.get(name[6:], (None, None))
            if lo is None:
                bad.append((name, "范围", "未登记的检查项"))
            elif not lo <= f.value <= hi:
                bad.append((name, "范围", "超出合理范围"))
        if name == "quantity" and not 1 <= f.value <= 100:
            bad.append((name, "范围", "超出合理范围"))
        if name in LEDGER_KEY and f.value not in ledger.get(LEDGER_KEY[name], set()):   # 第四层 跨来源
            bad.append((name, "跨来源", "台账中无此编号"))

    def val(n):
        f = fields.get(n)
        return f.value if f is not None and f.status == "present" else None

    if val("effective_date") and val("end_date") and val("effective_date") >= val("end_date"):   # 第三层 跨字段
        bad.append(("end_date", "跨字段", "终止日期不晚于生效日期"))
    if val("tiers.重大") and val("tiers.一般") and val("tiers.重大") > val("tiers.一般"):
        bad.append(("tiers.重大", "跨字段", "重大故障时限长于一般故障"))
    return bad
