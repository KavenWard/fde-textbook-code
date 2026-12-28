"""路由与复核队列规格（表11-9）。阈值为示意，须用开发集校准。"""

THRESHOLD = 0.80                       # 识别分数低于此值的字段转复核；分数不是概率
HIGH_RISK = ("tiers.",)                # 高风险字段清单：时限类
STATES = ("待复核", "复核中", "已确认", "已修改", "无法判断")
DUE_HOURS = 24                         # 复核时限，示意


def route(doc, fields, problems, issues):
    """返回(去向, {字段名: 原因})。同一份文档有一个字段需复核，整份一起展示。"""
    reasons = {}
    for name, layer, note in problems:
        reasons.setdefault(name, []).append(f"{layer}:{note}")
    for name, f in fields.items():
        if name.startswith(HIGH_RISK):
            reasons.setdefault(name, []).append("高风险字段")
        if f.status == "present":
            e = doc.by_id(f.source[0].element_id)
            if e is not None and e.conf is not None and e.conf < THRESHOLD:
                reasons.setdefault(name, []).append(f"识别分数{e.conf:.2f}低于阈值")
    for issue in issues:
        reasons.setdefault("_document", []).append(issue)
    for flag in doc.flags:
        if flag.startswith(("continuation_column_mismatch", "hidden_sheet", "formula_without_cache")):
            reasons.setdefault("_document", []).append(flag)
    return ("review" if reasons else "publish"), reasons
