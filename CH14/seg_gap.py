# 正文代码块14-8
def segment_by_gap(times, gap):
    """times升序；相邻间隔不超过gap（静默间隔）的归入同一序列。"""
    groups = []
    for t in times:
        if groups and t - groups[-1][-1] <= gap:
            groups[-1].append(t)
        else:
            groups.append([t])
    return groups
