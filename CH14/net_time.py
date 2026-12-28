# 正文代码块14-9
from datetime import timedelta

def merge_intervals(ivs):
    """合并半开区间[start, end)中重叠或首尾相接的部分。"""
    out = []
    for s, e in sorted(ivs):
        if out and s <= out[-1][1]:
            out[-1][1] = max(out[-1][1], e)
        else:
            out.append([s, e])
    return out

def net_duration(start, end, waits):
    """总时长扣除等待区间；先裁剪到[start, end)内，再合并，避免重复扣除。"""
    if end < start or any(e < s for s, e in waits): raise ValueError("区间终点早于起点")
    clipped = [(max(s, start), min(e, end))
               for s, e in waits if s < end and e > start]
    waited = sum((e - s for s, e in merge_intervals(clipped)), timedelta())
    return (end - start) - waited
