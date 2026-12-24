"""使用事件模型：字段由度量问题反推，事件名固定，必需属性在入库前校验。"""
from dataclasses import dataclass
from datetime import datetime

# 用户对系统建议的动作；shown 为系统展示建议，其余为用户响应
EVENTS = ("shown", "accepted", "modified", "rejected", "ignored", "handoff")
RESPONSES = ("accepted", "modified", "rejected", "handoff")   # 计入“有效任务”的响应
ENTRIES = ("standalone", "embedded", "message", "push")        # 接入位置，对应表24-4


@dataclass(frozen=True)
class UsageEvent:
    event_id: str      # 采集端生成的事件编号，重试时保持不变
    user_pseudo: str   # 假名用户编号，不含姓名与工号
    task_id: str       # 业务任务编号（如工单号），与业务系统对账用
    ts: datetime       # 事件发生时间，统一为UTC
    entry: str         # 入口：standalone / embedded / message / push
    event: str         # 动作：见 EVENTS
    version: str       # 系统版本，用于区分改版前后
    trace_id: str      # 调用链追踪号，与运行监控关联

    def problems(self):
        """返回必需属性与取值范围上的问题列表；空表示通过。"""
        out = []
        for name in ("event_id", "user_pseudo", "task_id", "version", "trace_id"):
            if not getattr(self, name):
                out.append(f"缺少{name}")
        if self.event not in EVENTS:
            out.append(f"未知动作{self.event}")
        if self.entry not in ENTRIES:
            out.append(f"未知入口{self.entry}")
        return out
