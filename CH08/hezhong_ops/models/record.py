# hezhong_ops/models/record.py（示意）：每次逻辑调用一条记录
import hashlib
from dataclasses import dataclass

@dataclass(frozen=True)
class CallRecord:
    call_id: str             # 逻辑调用编号
    ticket_id: str           # 工单编号，如TT-2026000517
    input_hash: str          # 描述句的摘要值，不存原文
    model_requested: str     # 请求时指定的版本快照
    model_reported: str      # 服务返回中报告的版本
    prompt_version: str      # 提示模板的版本号
    output: str | None       # 结构化输出，短，可全文保存
    validation: str          # 校验结果，四种取值
    failure: str | None      # 失败类别，见表7-3
    requests_sent: int       # 实际发出的请求数
    input_tokens: int
    output_tokens: int
    latency_ms: int
    handed_off: bool         # 是否转人工


def input_hash(text: str) -> str:
    """描述句的摘要值。短句的摘要可能被穷举还原，记录仍按内部数据保护。"""
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def validation_of(fails: list[str]) -> str:
    """把失败类别归为记录里的四种取值。"""
    if not fails:
        return "通过"
    if {"parse", "schema"} & set(fails):
        return "模式不合"
    if any(f.startswith(("rule_", "evidence_")) for f in fails):
        return "规则不合"
    return "未校验"               # 拒答、截断、超时等未进入校验
