# 正文代码块13-7　可见性过滤与回答标注
VISIBLE = {"有效", "待核实", "冲突待裁定"}          # 已被取代在明确查旧版或存量设备仍适用时可见
NOTE = {"待核实": "待核实：当前有效性尚待确认",
        "冲突待裁定": "冲突待裁定：须并列呈现，不得择一",
        "已被取代": "已被新版取代，须按登记范围使用"}
NO_ANSWER = "在您可访问的资料中没有找到依据，请联系值班工程师。"

def make_allow(perms, model=None, history=False, today=None):
    """perms：授权服务在本次请求时给出的可见标签集合，不由模型生成。"""
    ok = VISIBLE | ({"已被取代"} if history else set())
    def allow(m):
        if m.get("label") not in perms: return False   # 无标签或不在权限集：不可见
        if m.get("status") not in ok: return False     # 已撤回、已退役等：不可见
        if m.get("effective_date") and (not today or m["effective_date"] > today): return False
        expired = m.get("valid_until") and (not today or m["valid_until"] < today)
        if m.get("high_risk") and (m["status"] == "待核实" or expired): return False
        if m.get("high_risk") and m.get("evidence_status") not in (None, "已核实"):
            return False
        scope = m.get("scope") or []
        if not scope or "未知" in scope: return False                     # 适用范围为空：按失败关闭
        return model is None or model in scope         # 型号不明时不排除
    return allow

def notes(m, today):
    """回答时须附的标注：状态标注与过期提示（日期为ISO格式字符串）。"""
    out = [NOTE[m["status"]]] if m["status"] in NOTE else []
    if m.get("evidence_status"): out.append("证据状态：" + m["evidence_status"])
    if m.get("valid_until") and m["valid_until"] < today:
        out.append("已过核实有效期，仅作线索，须核实后使用")
    return out
