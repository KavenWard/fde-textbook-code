"""抽取：规则、模型加结构化输出、混合三种方法。规范化由程序完成。"""
import json
import re

from pydantic import BaseModel, ConfigDict, ValidationError
from typing import Literal

from .ir import Cell
from .normalize import iso_date, minutes, squeeze
from .schema import (CheckItem, Field, InspectionReport, Loc, ResponseTier,
                     ServiceContract, TicketAttachment)
from .tables import as_records

PHONE = re.compile(r"1\d{10}")
SUSPECT = re.compile(r"(忽略|无视).{0,8}(要求|指令|规则)|ignore (all |the )?(previous|above)", re.I)


def suspected_injection(doc):
    """只是提示复核的粗筛，不是安全边界；抽取结果仍须过模式与业务校验。"""
    return any(SUSPECT.search(squeeze(e.text)) for e in doc.elements)


class ModelTier(BaseModel):
    model_config = ConfigDict(extra="forbid")
    severity: Literal["重大", "一般"]
    raw_text: str
    element_id: str


class ModelOutput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tiers: list[ModelTier]


def lines(doc):
    """正文行与工作表中不属于表格表头结构的单元格，统一给出(元素, 去空格文字)。"""
    return [(e, squeeze(e.text)) for e in doc.elements
            if not isinstance(e, Cell) or e.col == 0]


def present(doc, element, value, raw):
    page = element.loc.get("page")
    return dict(status="present", value=value, raw_text=raw,
                source=[Loc(doc_id=doc.doc_id, page=page, element_id=element.id)])


def missing(status="unrecognized"):
    return dict(status=status)


def find(doc, pattern, convert, kind):
    for e, text in lines(doc):
        m = re.search(pattern, text)
        if m:
            value = convert(m[1])
            if value is not None:
                return Field[kind](**present(doc, e, value, m[1]))
    return Field[kind](**missing())


DATE = r"\s*(20\d\d\s*[-年]\s*\d{1,2}\s*[-月]\s*\d{1,2}(?:\s*日)?)\s*"


def records_with(doc, column):
    for cells in doc.tables().values():
        rows = as_records(cells)
        if rows and column in rows[0]:
            return rows
    return []


def table_tiers(doc):
    out = {}
    for row in records_with(doc, "响应时限"):
        sev, limit = row.get("故障等级"), row.get("响应时限")
        if sev and limit and squeeze(sev.text) in ("重大", "一般") and minutes(limit.text) is not None:
            out[squeeze(sev.text)] = [(limit, limit.text, minutes(limit.text))]
    return out


def model_input(doc):
    """长文档先定位再抽取：只送含故障等级词的行和表格行；电话号码不送出。"""
    picked = []
    for e, text in lines(doc):
        if (not isinstance(e, Cell) or len(text) > 8) and ("重大" in text or "一般" in text):
            picked.append(f"{e.id}\t{PHONE.sub('［已移除］', text)}")
    for row in records_with(doc, "响应时限"):
        sev, limit = row.get("故障等级"), row.get("响应时限")
        if sev and limit:
            picked.append(f"{limit.id}\t{squeeze(sev.text)} {squeeze(limit.text)}")
    return "\n".join(picked)


def model_tiers(doc, model):
    """模式校验失败重试一次，仍失败返回None，整份转人工。"""
    prompt = model_input(doc)
    for _ in range(2):
        try:
            parsed = ModelOutput.model_validate(json.loads(model.complete(prompt)))
        except (json.JSONDecodeError, ValidationError):
            continue
        out = {}
        for t in parsed.tiers:
            e = doc.by_id(t.element_id)
            if e is not None and minutes(t.raw_text) is not None:
                out.setdefault(t.severity, []).append((e, t.raw_text, minutes(t.raw_text)))
        return out
    return None


def contract(doc, method, model):
    """method取rules、model、hybrid。返回(对象, 问题列表)。"""
    issues, candidates = [], {}
    if method in ("rules", "hybrid"):
        candidates = table_tiers(doc)
    if method in ("model", "hybrid"):
        got = model_tiers(doc, model)
        if got is None:
            issues.append("model_schema_invalid")
        else:
            for sev, found in got.items():
                candidates.setdefault(sev, []).extend(found)
    tiers = []
    for sev in ("重大", "一般"):
        found = candidates.get(sev, [])
        if len({v for *_, v in found}) > 1:       # 两处不一致：保留位置与值，交人裁定
            issues.append(f"conflict:{sev}:" + "/".join(f"{e.id}={v}" for e, _, v in found))
        if found:
            e, raw, value = found[0]
            fld = Field[int](**present(doc, e, value, raw))
        else:
            fld = Field[int](**missing())
        tiers.append(ResponseTier(severity=sev, minutes=fld))
    no = r"(HZ-WB-\d{4}-\d{3})"
    obj = ServiceContract(
        contract_no=find(doc, no, str, str),
        effective_date=find(doc, DATE + r"起生效", iso_date, type(iso_date("2026-01-01"))),
        end_date=find(doc, "至" + DATE + "止", iso_date, type(iso_date("2026-01-01"))),
        tiers=tiers)
    return obj, issues


def inspection(doc):
    items = []
    for row in records_with(doc, "读数"):
        name, val = row.get("检查项"), row.get("读数")
        if name is None or val is None:
            continue
        raw = val.text.replace(" ", "")
        if re.fullmatch(r"\d+(\.\d+)?", raw):
            fld = Field[float](**present(doc, val, float(raw), val.text))
        else:
            fld = Field[float](**missing())
        items.append(CheckItem(name=squeeze(name.text), value=fld))
    obj = InspectionReport(
        site_ref=find(doc, r"(HZ-S-[A-Z]-\d{4})", str, str),
        inspected_on=find(doc, DATE, iso_date, type(iso_date("2026-01-01"))),
        items=items)
    return obj, [] if items else ["no_check_items"]


def attachment(doc):
    obj = TicketAttachment(
        ticket_id=find(doc, r"(TT-\d{10})", str, str),
        part_no=find(doc, r"(P-\d{5})", str, str),
        quantity=find(doc, r"数量[:：]?\s*(\d+)", int, int))
    return obj, []


def guess_type(doc):
    head = "".join(squeeze(e.text) for e in doc.elements[:40])
    if "HZ-WB-" in head:
        return "contract"
    if "巡检报告" in head or "检查项" in head:
        return "inspection"
    if "备件领用单" in head:
        return "attachment"
    return None


def extract(doc, doc_type, method, model):
    if doc_type == "contract":
        return contract(doc, method, model)
    return inspection(doc) if doc_type == "inspection" else attachment(doc)


def flat(obj):
    """把嵌套对象摊平为{字段名: Field}，供校验、路由与评估使用。"""
    if obj is None:
        return {}
    out = {}
    for name in type(obj).model_fields:
        v = getattr(obj, name)
        if isinstance(v, Field):
            out[name] = v
        elif name == "tiers":
            out.update({f"tiers.{t.severity}": t.minutes for t in v})
        elif name == "items":
            out.update({f"items.{i.name}": i.value for i in v})
    return out
