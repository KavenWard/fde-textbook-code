"""合成使用事件，用于验证脚本。数据完全虚构，缺陷按已知数量注入，便于核对检出结果。"""
import random
from datetime import datetime, timedelta, timezone

from .events import UsageEvent

UTC = timezone.utc
START = datetime(2026, 3, 2, tzinfo=UTC)          # 示意：周一
SHIFTS = {"早": (0, 8), "中": (8, 16), "夜": (16, 0)}   # UTC小时


def generate(seed=7, n_users=24, days=28, tasks_per_day=40):
    rng = random.Random(seed)
    users = [f"u{i:02d}" for i in range(n_users)]
    shift_of = {u: list(SHIFTS)[i % 3] for i, u in enumerate(users)}
    roster = {u: SHIFTS[shift_of[u]] for u in users}
    # 每人的使用倾向：约三分之一几乎不用，其余有高有低
    propensity = {u: (0.0 if i % 3 == 0 else rng.choice([0.35, 0.55, 0.75])) for i, u in enumerate(users)}
    fade = {u for i, u in enumerate(users) if i % 3 != 0 and i % 4 == 1}   # 前两周使用、之后停用的用户
    shared_account = "u10"                          # 用于注入“账号共用”
    events, eligible_tasks, truth = [], [], dict(dup=0, orphan=0, order=0, lost=0)
    used_pairs, seq = [], 0

    def make(u, t, ts, ev, entry="embedded"):
        nonlocal seq
        seq += 1
        return UsageEvent(f"e{seq:06d}", u, t, ts, entry, ev, "v1.3", f"tr{seq:06d}")

    for d in range(days):
        week = d // 7
        for k in range(tasks_per_day):
            tid = f"TT-{d:03d}{k:03d}"
            if rng.random() > 0.8:                  # 约80%的任务适合使用系统
                continue
            eligible_tasks.append(tid)
            u = rng.choice(users + [shared_account] * 3)   # 共用账号被更多人使用
            h = SHIFTS[shift_of[u]][0] + rng.randrange(0, 8)
            if u == shared_account and rng.random() < 0.4:
                h = rng.randrange(0, 24)            # 共用账号在班次外也有活动
            ts = START + timedelta(days=d, hours=h % 24, minutes=rng.randrange(60), seconds=rng.randrange(60))
            if u in fade and d >= 14:
                continue
            if rng.random() > (min(0.95, propensity[u] + 0.05 * week) if propensity[u] else 0.0):
                continue                            # 本任务没有用系统
            used_pairs.append((u, tid))
            if rng.random() < 0.05:                 # 整条任务的事件全部丢失
                truth["lost"] += 1
                continue
            r = rng.random()
            resp = ("accepted" if r < 0.55 else "modified" if r < 0.75 else "rejected" if r < 0.85
                    else "handoff" if r < 0.90 else "ignored")
            shown = make(u, tid, ts, "shown")
            resp_ts = ts + timedelta(seconds=rng.randrange(20, 240))
            if rng.random() < 0.02 and resp != "ignored":   # 时钟错乱：响应早于展示
                resp_ts = ts - timedelta(seconds=90)
                truth["order"] += 1
            response = make(u, tid, resp_ts, resp)
            if rng.random() < 0.03 and resp != "ignored":   # 展示漏记
                truth["orphan"] += 1
                events.append(response)
                continue
            events += [shown, response]
            if rng.random() < 0.04:                 # 重试造成重复
                events.append(UsageEvent(f"e{seq + 100000:06d}", u, tid, ts + timedelta(seconds=2), "embedded", "shown", "v1.3", shown.trace_id))
                truth["dup"] += 1
    # 两个未登记的测试账号；与名册对不上
    for i in range(6):
        events.append(make("test01", f"TT-T{i:03d}", START + timedelta(days=3, hours=i), "shown"))
    return dict(events=events, roster=roster, users=users, eligible_tasks=eligible_tasks,
                used_pairs=used_pairs, truth=truth, shared=shared_account, shift_of=shift_of)
