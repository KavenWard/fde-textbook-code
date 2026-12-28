# 正文代码块14-10
ROUTES = {"sql", "docs", "multi", "timeline", "refuse"}
NEED_SITE = {"timeline", "multi"}

def validate_route(cand, link_status, allowed, tau=0.8):
    """cand是规则、分类器或模型给出的候选；link_status是各站点提及的链接状态。
    程序只会把候选收紧为clarify（追问）或refuse（拒答），不会放宽。"""
    r = cand.get("route")
    if r not in ROUTES:
        return "clarify", "路由不在白名单"
    if r == "refuse":
        return "refuse", "范围外"
    if r not in allowed:
        return "refuse", "无权使用该能力"
    if not 0 <= cand.get("confidence", 0) <= 1 or cand.get("confidence", 0) < tau:
        return "clarify", "置信度不足"
    if r in NEED_SITE and (not link_status
                           or any(s != "linked" for s in link_status)):
        return "clarify", "站点未能唯一对应"
    tr = cand.get("time_range")
    if r in NEED_SITE and not tr:
        return "clarify", "缺少时间范围"
    if tr and (len(tr) != 2 or not tr[0] < tr[1]):
        return "clarify", "时间范围无效"
    return r, "通过"
