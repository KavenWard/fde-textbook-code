"""语义层与登记（示意）：指标、维度、条件、口径、联接路径、白名单、新鲜度。"""
import re

MAX_ROWS = 50                       # 展示行数上限（示意）
MAX_PLAN_ROWS = 1_000                # placeholder
MAX_TOTAL_COST = 5_000.0              # placeholder
STMT_TIMEOUT_MS = 5000
WARN_AFTER_H, ERROR_AFTER_H = 30, 54   # 新鲜度两档阈值（示意，待David与Alice确认）

STD_SITE = re.compile(r"^HZ-S-[EWNS]-\d{4}$")
STATUS_VALUES = ["新建", "处理中", "已解决", "已关闭", "已完成"]   # 已完成为已停用的旧取值
PART_STATUS_VALUES = ["未到库", "已到库待领出", "已领出"]

# 视图及其放行的列（与数据库侧的列权限由同一份登记生成）
VIEWS = {
    "v_tickets": ["ticket_id", "site_ref", "ne_id", "opened_at", "closed_at", "status", "severity", "engineer_id"],
    "v_ticket_parts": ["ticket_id", "part_id", "part_status"],
    "v_network_elements": ["ne_id", "ne_type", "site_ref"],
    "v_sites": ["site_ref", "site_name", "region_code"],
    "v_stock": ["part_id", "qty_onhand"],
    "v_data_loads": ["source", "exported_at", "loaded_at", "row_count"],
}

# 维度与过滤字段：表达式、所需联接、对工单是一对一还是一对多
FIELDS = {
    "site_ref":    ("t.site_ref", (), "1:1"),
    "ne_id":       ("t.ne_id", (), "1:1"),
    "status":      ("t.status", (), "1:1"),
    "severity":    ("t.severity", (), "1:1"),
    "engineer_id": ("t.engineer_id", (), "1:1"),
    "ne_type":     ("n.ne_type", ("ne",), "1:1"),
    "ne_site_ref": ("n.site_ref", ("ne",), "1:1"),
    "region_code": ("s.region_code", ("ne", "site"), "1:1"),
    "part_id":     ("p.part_id", ("parts",), "1:N"),
    "part_status": ("p.part_status", ("parts",), "1:N"),
}
JOINS = {
    "ne":    "JOIN v_network_elements AS n ON n.ne_id = t.ne_id",
    "site":  "JOIN v_sites AS s ON s.site_ref = n.site_ref",
    "parts": "JOIN v_ticket_parts AS p ON p.ticket_id = t.ticket_id",
}
JOIN_ORDER = ["ne", "site", "parts"]
TIME_FIELDS = {"opened_at": "t.opened_at", "closed_at": "t.closed_at"}
OPS = {"=", "in", ">=", "<"}

# 条件：具名条件在不同口径下的表达式；表达式里的%(...)s为参数
CONDITIONS = {
    "waiting_parts": {"joins": ("parts",), "calibers": {
        "not_arrived": "p.part_status = %(c_wait)s",
        "not_picked_up": "p.part_status IN (%(c_wait)s, %(c_wait2)s)"}, "default": "not_arrived"},
    "unclosed": {"joins": (), "calibers": {"plain": "t.closed_at IS NULL"}, "default": "plain"},
    "overdue": {"joins": (), "calibers": {
        "start_opened": ("COALESCE(t.closed_at, %(asof)s) - t.opened_at > CASE t.severity "
                         "WHEN 1 THEN interval '4 hours' WHEN 2 THEN interval '8 hours' "
                         "ELSE interval '24 hours' END")}, "default": "start_opened"},
    "resolved": {"joins": (), "calibers": {"raw_status": "t.status = %(c_resolved)s"}, "default": "raw_status"},
}
CALIBER_PARAMS = {"c_wait": "未到库", "c_wait2": "已到库待领出", "c_resolved": "已解决"}

METRICS = {"ticket_count": "distinct", "ticket_list": "list", "stock_qty": "stock"}

# 口径登记（词 → 处理方式）。status均为待认定；treatment见10.2.3
CALIBER_REGISTRY = {
    "超时限": {"aliases": ["超时限", "超时", "超限"], "treatment": "default", "default": "start_opened",
              "status": "待认定", "note": "起点按开单时刻计算，是否改为电话通知时刻待认定"},
    "已解决": {"aliases": ["已解决"], "treatment": "default", "default": "raw_status",
              "status": "待认定", "note": "按状态字段原值“已解决”统计，含义（告警已清除或根因已关闭）尚未统一"},
    "等备件": {"aliases": ["等备件"], "treatment": "show_both", "status": "待认定",
              "candidates": ["not_arrived", "not_picked_up"]},
    "东区":   {"aliases": ["东区"], "treatment": "ask", "status": "待认定",
              "options": ["区域码为E的站点", "整个东部区域"]},
    "可用库存": {"aliases": ["可用库存", "可用数量", "还可用"], "treatment": "handoff", "status": "待认定",
              "note": "账面、已预留、可用三个数量的字段与口径未登记"},
}
UNREGISTERED_TERMS = ["紧急工单", "重大故障", "严重故障", "高危工单"]

# 答复中使用的中文标签
COND_LABELS = {"waiting_parts": "等备件", "unclosed": "未关闭", "overdue": "超时限", "resolved": "已解决"}
CALIBER_LABELS = {"not_arrived": "备件尚未到库", "not_picked_up": "备件尚未领出（含已到库待领出）",
                  "plain": "关闭时刻为空", "start_opened": "自开单时刻起计时，超过按严重度规定的时限",
                  "raw_status": "状态字段取值为“已解决”"}
FIELD_LABELS = {"ne_site_ref": "网元所属站点", "ne_id": "网元", "status": "状态", "severity": "严重度", "engineer_id": "处理人",
                "ne_type": "网元类型", "region_code": "区域码", "part_id": "备件", "part_status": "备件状态", "opened_at": "开单时刻", "closed_at": "关闭时刻"}

SITE_HINT = "标准写法形如HZ-S-E-0173；工单中另有E173、东区173站等写法，目前未统一，助手不作猜测"
SITE_LIKE = "HZ-S-_-____"
