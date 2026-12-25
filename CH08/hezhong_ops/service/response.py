# hezhong_ops/service/response.py：一张工单的核对结果
from dataclasses import dataclass, field
from typing import Optional
ACTIONS, DEADLINES = ("flag", "no_flag", "handoff"), ("ok", "near", "over")
RESPONSE_VERSION = "1"
# 转交原因，取值见表8-3；顺序即主要原因的固定优先级
REASONS = ("read_failed", "field_invalid", "no_contract", "deadline_param",
           "part_status_diverge", "records_conflict", "swap_without_parts",
           "model_failed", "rule_error")
@dataclass(frozen=True)
class Handoff:                       # 转交材料的后三项，第一项即seen
    preliminary: Optional[str]       # 初步判断及依据，没有则为None
    reason: str                      # 转交原因，取值见表8-3
    next_step: str                   # 需要谁补什么

@dataclass(frozen=True)
class Verdict:
    ticket_id: str
    action: str                      # flag、no_flag或handoff
    seen: tuple                      # 本次读取的记录编号
    waiting: Optional[bool] = None
    deadline: Optional[str] = None   # ok、near或over
    basis: tuple = ()                # 所引记录编号
    handoff: Optional[Handoff] = None
    versions: dict = field(default_factory=dict)   # 由运行器写入
    def __post_init__(self):
        if self.action not in ACTIONS:
            raise ValueError("action不合法")
        if (self.action == "handoff") != (self.handoff is not None):
            raise ValueError("转人工必须附转交材料，其余结论不得附")
        if self.action != "handoff" and (
                self.waiting is None or self.deadline not in DEADLINES):
            raise ValueError("作答须同时给出waiting与deadline")
        if self.handoff is not None and self.handoff.reason not in REASONS:
            raise ValueError("转交原因不在约定取值内")
        if not set(self.basis) <= set(self.seen):
            raise ValueError("引用了本次未读取的记录")
