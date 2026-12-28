"""抽取管道：接入、解析、抽取、校验、路由。结果按内容摘要、管道与模式版本确定键。"""
import json
from dataclasses import asdict, dataclass

from . import extract, parse, route
from .intake import Rejected
from .model import StandInModel
from .ocr import OcrUnavailable
from .validate import validate

SCHEMA_VERSIONS = "c1+i1+a1"


@dataclass
class Result:
    name: str
    outcome: str                    # publish / review / returned / failed / retry（表11-9与表11-10）
    doc_type: str | None = None
    reasons: dict | None = None
    obj: object = None
    doc: object = None
    key: str = ""
    access: str = "内部"            # 访问标签随原件继承，派生物不得低于原件


def run(name, data, ledger, method="hybrid", model=None, access="内部"):
    model = model or StandInModel()
    try:
        doc = parse.parse(name, data)
    except Rejected as e:
        outcome = "returned" if e.kind == "quality" else "failed"
        return Result(name, outcome, reasons={"_document": [e.reason]}, access=access)
    except OcrUnavailable as e:
        return Result(name, "retry", reasons={"_document": [f"识别服务不可用：{e}"]}, access=access)
    except Exception as e:                  # 解析器异常不得静默丢件
        return Result(name, "failed", reasons={"_document": [f"解析异常：{type(e).__name__}"]}, access=access)
    key = f"{doc.doc_id[:16]}-{doc.versions['pipeline']}-{SCHEMA_VERSIONS}-{method}"
    doc_type = extract.guess_type(doc)
    if doc_type is None:
        return Result(name, "returned", None, {"_document": ["文档类型未知"]}, None, doc, key, access)
    obj, issues = extract.extract(doc, doc_type, method, model)
    if extract.suspected_injection(doc):
        issues.append("suspected_injection")
    fields = extract.flat(obj)
    outcome, reasons = route.route(doc, fields, validate(doc, fields, ledger), issues)
    return Result(name, outcome, doc_type, reasons, obj, doc, key, access)


class Store:
    """原件与结果只增不改：同一键直接复用；删除留墓碑，已删除内容不得恢复。"""

    def __init__(self):
        self.results, self.tombstones = {}, {}

    def put(self, doc_id, result):
        if doc_id in self.tombstones:
            raise PermissionError("该原件已删除，不得重新写入")
        return self.results.setdefault(result.key, result)

    def delete(self, doc_id, reason):
        for k in [k for k, r in self.results.items() if r.doc.doc_id == doc_id]:
            del self.results[k]
        self.tombstones[doc_id] = reason


def review_queue(results):
    """复核队列：带依据展示。每个字段给出原文片段与来源位置。"""
    rows = []
    for r in results:
        if r.outcome != "review":
            continue
        fields = extract.flat(r.obj)
        for name, why in r.reasons.items():
            f = fields.get(name)
            loc = r.doc.by_id(f.source[0].element_id).loc if f is not None and f.source else None
            rows.append({"file": r.name, "field": name, "why": why, "raw_text": f.raw_text if f else None,
                         "value": str(f.value) if f else None, "location": loc,
                         "state": route.STATES[0], "due_hours": route.DUE_HOURS, "access": r.access})
    return rows
