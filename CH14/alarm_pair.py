# 正文代码块14-7
from datetime import timedelta

def pair_alarms(events, flap_gap=timedelta(minutes=5)):
    """events按时间升序，元素为（时刻，对象，类型，动作），动作为raise或clear。
    返回告警段列表和统计；没有起点的恢复保留在异常记录中。"""
    segs, cur, stats = [], {}, {"orphan_clear": 0, "orphan_events": []}
    for t, obj, typ, act in events:
        if act not in {"raise", "clear"}: raise ValueError("未知告警动作")
        key = (obj, typ)
        seg = cur.get(key)
        if act == "raise":
            if seg and seg["end"] is None:
                seg["repeat"] += 1                  # 重复上报，只计数
            elif seg and t - seg["end"] <= flap_gap:
                seg["end"] = None              # 抖动，并入上一段
                seg["flaps"] += 1
            else:
                cur[key] = seg = {"key": key, "start": t, "end": None,
                                  "repeat": 0, "flaps": 0}
                segs.append(seg)
        elif seg and seg["end"] is None:
            seg["end"] = t                              # 正常恢复
        else:
            stats["orphan_clear"] += 1
            stats["orphan_events"].append((t, obj, typ, act))
    return segs, stats
