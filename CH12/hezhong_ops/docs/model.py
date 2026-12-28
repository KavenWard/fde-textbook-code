"""登记表的模式与状态转换（12.3、代码块12-2）。"""
from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ALLOWED = {
    "草稿": {"有效", "已撤回"},
    "有效": {"待核实", "冲突待裁定", "已被取代", "已退役", "已撤回"},
    "待核实": {"有效", "冲突待裁定", "已被取代", "已退役", "已撤回"},
    "冲突待裁定": {"有效", "待核实", "已被取代", "已退役", "已撤回"},
    "已被取代": {"待核实", "冲突待裁定", "已退役", "已撤回"},
    "已退役": {"已撤回"},  # 恢复使用须重新登记为草稿
    "已撤回": set(),   # 终态
}
SEARCHABLE = {"有效", "待核实", "冲突待裁定", "已被取代"}


def check_transition(old, new, approver, approvers):
    errs = []
    if new not in ALLOWED.get(old, set()):
        errs.append(f"非法转换：{old} -> {new}")
    if approver not in approvers:
        errs.append("批准人无权限")
    return errs


def check_searchable(rec):
    errs = []
    if rec["status"] in SEARCHABLE:
        if not rec.get("owner"):
            errs.append("可检索条目缺少负责人")
        if not rec.get("access", {}).get("level"):
            errs.append("可检索条目缺少密级")
        scope = rec.get("applies_to") or {}
        if any(scope.get(k) in (None, "", "未知", [], ["未知"])
               for k in ("device_class", "model", "firmware", "region")):
            errs.append("适用范围未知的条目不得进入可检索状态")
    return errs


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Source(Strict):
    system: str
    path: str
    sha256: str
    body_sha256: str
    chain: list[str]


class AppliesTo(Strict):
    device_class: list[str] | str = "未知"     # 缺省视为未知
    model: list[str] | str = "未知"
    firmware: str = "未知"
    region: str = "未知"
    hardware_batch: str | None = None


class Access(Strict):
    level: Literal["内部", "受限", "严格受限"]
    customer_related: bool
    contains_pii: bool


class Verification(Strict):
    date: date
    source: str
    conclusion: Literal["核实通过", "待核", "已推翻"]


class Param(Strict):
    alarm: str
    name: str
    value: float
    unit: str


class Ref(Strict):
    id: str
    version: str


class Entry(Strict):
    id: str = Field(pattern=r"^KB-[A-Z]{3}-\d{4}$")
    version: str
    title: str
    content_type: Literal["事实与参数", "程序与规程", "案例与复盘", "经验与判断"]
    status: Literal["草稿", "有效", "待核实", "冲突待裁定", "已被取代", "已退役", "已撤回"]
    risk: Literal["高", "一般"]
    evidence_status: Literal["已核实", "单一来源", "已推翻"]
    verifications: list[Verification] = []
    source: Source
    owner: str
    approver: str
    reviewer: str
    applies_to: AppliesTo
    effective_date: date
    last_verified: date
    valid_days: int = Field(gt=0)
    status_changed_at: date
    access: Access
    supersedes: list[Ref] = []
    conflicts_with: list[str] = []
    params: list[Param] = []
