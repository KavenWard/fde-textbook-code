"""四个采纳指标的计算。分子、分母口径与表24-1一致；入参应为已去重的事件。"""
from collections import defaultdict
from datetime import datetime

from .events import RESPONSES


def valid_tasks(events, start, end):
    """有效任务：统计期内，任务展示过建议，且用户给出接受、修改、拒绝或转人工之一。
    返回{(user_pseudo, task_id)}。仅被忽略的展示不计入。"""
    seen = defaultdict(set)
    for e in events:
        if start <= e.ts < end:
            seen[(e.user_pseudo, e.task_id)].add(e.event)
    return {k for k, v in seen.items() if "shown" in v and v & set(RESPONSES)}


def user_adoption_rate(events, eligible_users, start, end):
    """用户采纳率 = 完成至少一次有效任务的用户数 / 符合使用条件的目标用户数。"""
    users = {u for u, _ in valid_tasks(events, start, end)} & set(eligible_users)
    return len(users) / len(eligible_users), len(users), len(eligible_users)


def task_coverage(events, eligible_tasks, start, end):
    """任务覆盖率 = 实际使用系统的合格任务数 / 适合使用系统的任务总数。"""
    done = {t for _, t in valid_tasks(events, start, end)} & set(eligible_tasks)
    return len(done) / len(eligible_tasks), len(done), len(eligible_tasks)


def suggestion_acceptance(events, start, end):
    """建议接受率 = (接受 + 修改后采用) / 已展示建议数，式24-1。"""
    n = defaultdict(int)
    for e in events:
        if start <= e.ts < end:
            n[e.event] += 1
    if n["shown"] == 0:
        return float("nan"), 0, 0
    used = n["accepted"] + n["modified"]
    return used / n["shown"], used, n["shown"]


def repeat_usage(events, base, follow):
    """重复使用率 = 后续周期仍有有效任务的用户 / 基期有有效任务的用户。base、follow为(start, end)。"""
    b = {u for u, _ in valid_tasks(events, *base)}
    f = {u for u, _ in valid_tasks(events, *follow)}
    if not b:
        return float("nan"), 0, 0
    return len(b & f) / len(b), len(b & f), len(b)
