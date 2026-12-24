"""自主程度的升降判定：规则写成“事件、阈值、判断人、动作”四项；升级逐级、降级即时、恢复要连续达标。
阈值均为示意，实际数值由结果责任人在《采纳计划》中认定。"""
from dataclasses import dataclass, field

LEVELS = ("L0", "L1", "L2", "L3", "L4")
# 动作类别允许的最高级别：不可逆动作不设L3以上；有实质影响的写入沿用16.5的分级与审批
MAX_LEVEL = {"read": 4, "reversible": 3, "irreversible": 2}

UP = dict(min_valid=150, eval_margin=0.03, max_correction=0.30, max_over_upper=0.35)
DOWN = dict(max_correction=0.40, max_backlog_days=2)
RECOVER_PERIODS = 3                  # 降级后须连续3个周期无触发才允许恢复申请


@dataclass(frozen=True)
class Rule:
    event: str
    threshold: str
    judge: str
    action: str


@dataclass
class Evidence:
    eval_margin: float              # 评估集结果相对门槛的余量（第5章）
    n_valid: int                    # 建议模式下的有效任务数
    correction_rate: float          # 更正率 = (修改+拒绝) / 有响应的建议数
    over_upper: float               # 过度依赖率的95%区间上限
    rollback_drill: bool            # 回退演练已通过（第21章）
    review_capacity_ok: bool        # 复核容量足够
    hard_fail: bool = False
    drift_alarm: bool = False
    backlog_days: int = 0


def upgrade_check(level, action_class, ev):
    """返回(是否具备升级条件, 未满足项)。只允许升一级，且不超过动作类别的上限。"""
    miss = []
    if level + 1 > MAX_LEVEL[action_class]:
        miss.append(f"{action_class}类动作上限为L{MAX_LEVEL[action_class]}")
    if ev.eval_margin < UP["eval_margin"]:
        miss.append("评估集余量不足")
    if ev.n_valid < UP["min_valid"]:
        miss.append("有效任务数不足")
    if ev.correction_rate > UP["max_correction"]:
        miss.append("更正率偏高")
    if ev.over_upper > UP["max_over_upper"]:
        miss.append("过度依赖率区间上限偏高")
    if not ev.rollback_drill:
        miss.append("回退演练未通过")
    if not ev.review_capacity_ok:
        miss.append("复核容量不足")
    return (not miss), miss


def downgrade_triggers(ev):
    t = []
    if ev.hard_fail:
        t.append("硬失败")
    if ev.correction_rate > DOWN["max_correction"]:
        t.append("更正率超阈值")
    if ev.drift_alarm:
        t.append("漂移告警")
    if ev.backlog_days > DOWN["max_backlog_days"]:
        t.append("复核积压")
    return t


@dataclass
class State:
    level: int = 1                  # 首次上线从L1开始
    clear: int = 0                  # 降级后连续无触发的周期数
    degraded: bool = False
    log: list = field(default_factory=list)

    def step(self, action_class, ev, approved_by_owner=False):
        """一个周期的判定。降级无需审批；升级与恢复须结果责任人确认。"""
        trig = downgrade_triggers(ev)
        if trig and self.level > 0:
            self.level -= 1
            self.clear, self.degraded = 0, True
            self.log.append(("降级", f"L{self.level}", "、".join(trig)))
            return self.level
        self.clear = self.clear + 1 if self.degraded else self.clear
        ok, miss = upgrade_check(self.level, action_class, ev)
        if self.degraded and self.clear < RECOVER_PERIODS:
            self.log.append(("保持", f"L{self.level}", f"恢复观察{self.clear}/{RECOVER_PERIODS}"))
        elif ok and approved_by_owner:
            self.level += 1
            self.degraded, self.clear = False, 0
            self.log.append(("升级", f"L{self.level}", "条件满足且已确认"))
        else:
            self.log.append(("保持", f"L{self.level}", "、".join(miss) or "等待确认"))
        return self.level
