"""使用数据的四类质量问题：缺失、重复、时钟与顺序错乱、身份映射错误。
每个函数只检出，不修改原数据；去重单独提供，且以事件键为准。"""
from collections import defaultdict
from datetime import timedelta

from .events import RESPONSES


def dedupe(events, window_s=5):
    """重复：同一用户、任务、动作、版本在window_s秒内再次出现，保留最早一条。"""
    kept, last = [], {}
    for e in sorted(events, key=lambda x: x.ts):
        key = (e.user_pseudo, e.task_id, e.event, e.version)
        if key in last and (e.ts - last[key]).total_seconds() <= window_s:
            continue
        last[key] = e.ts
        kept.append(e)
    return kept


def duplicate_count(events, window_s=5):
    return len(events) - len(dedupe(events, window_s))


def orphan_responses(events):
    """缺失（一）：有响应而无对应的展示，说明展示事件漏记。"""
    shown = {(e.user_pseudo, e.task_id) for e in events if e.event == "shown"}
    return [e for e in events if e.event in RESPONSES and (e.user_pseudo, e.task_id) not in shown]


def sample_gap(events, observed):
    """缺失（二）：与现场抽样观察对照。observed为(user_pseudo, task_id)列表，
    返回观察到、但事件表中没有任何记录的比例。"""
    have = {(e.user_pseudo, e.task_id) for e in events}
    if not observed:
        return 0.0
    return sum(1 for o in observed if o not in have) / len(observed)


def order_violations(events, now, max_future_s=60):
    """时钟与顺序：响应早于同一任务的展示，或时间晚于入库时刻。"""
    first_shown = {}
    for e in events:
        if e.event == "shown":
            k = (e.user_pseudo, e.task_id)
            first_shown[k] = min(first_shown.get(k, e.ts), e.ts)
    bad = []
    for e in events:
        k = (e.user_pseudo, e.task_id)
        early = e.event in RESPONSES and k in first_shown and e.ts < first_shown[k]
        future = e.ts > now + timedelta(seconds=max_future_s)
        if early or future:
            bad.append(e)
    return bad


def identity_problems(events, roster, off_shift_limit=0.3):
    """身份映射：不在名册内的假名；以及班次外事件占比过高的账号（疑似共用）。
    roster: {user_pseudo: (起始小时, 结束小时)}，小时为UTC，起始大于结束表示跨零点。"""
    unmapped = sorted({e.user_pseudo for e in events if e.user_pseudo not in roster})
    total, off = defaultdict(int), defaultdict(int)
    for e in events:
        if e.user_pseudo not in roster:
            continue
        a, b = roster[e.user_pseudo]
        h = e.ts.hour
        inside = (a <= h < b) if a < b else (h >= a or h < b)
        total[e.user_pseudo] += 1
        off[e.user_pseudo] += 0 if inside else 1
    shared = sorted(u for u in total if total[u] >= 20 and off[u] / total[u] > off_shift_limit)
    return unmapped, shared
