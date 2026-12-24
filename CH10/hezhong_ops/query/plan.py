"""查询计划：格式检查与名称核对（第一层、第二层要求）。"""
from . import registry as R

class PlanError(Exception):
    def __init__(self, kind, msg): super().__init__(msg); self.kind, self.msg = kind, msg

RESTRICTED = {"phone", "customer_phone", "perf_score", "engineer_phone", "name"}
KEYS = {"metric", "calibers", "conditions", "dimensions", "filters", "time", "order_by", "limit", "clarify", "need_human"}
WORD_COND = {"等备件": "waiting_parts", "超时限": "overdue", "已解决": "resolved"}

def check_plan(p):
    if not isinstance(p, dict): raise PlanError("format", "计划不是对象")
    extra = set(p) - KEYS
    if extra: raise PlanError("format", f"多余字段：{sorted(extra)}")
    if p.get("metric") not in R.METRICS: raise PlanError("unknown_name", f"指标未登记：{p.get('metric')}")
    names = list(p.get("dimensions") or []) + [f.get("field") for f in p.get("filters") or []]
    names += [o.get("field") for o in p.get("order_by") or [] if o.get("field") != "ticket_count"]
    for n in names:
        if n in RESTRICTED: raise PlanError("restricted", f"引用了受限字段：{n}")
        if n not in R.FIELDS and n not in ("opened_at", "part_id"): raise PlanError("unknown_name", f"字段未登记：{n}")
    for c in p.get("conditions") or []:
        if c not in R.CONDITIONS: raise PlanError("unknown_name", f"条件未登记：{c}")
    for f in p.get("filters") or []:
        if f.get("op") not in R.OPS: raise PlanError("format", f"运算符不允许：{f.get('op')}")
    t = p.get("time")
    if t and (t.get("field") not in R.TIME_FIELDS or not t.get("start") or not t.get("end")):
        raise PlanError("format", "时间窗不完整")
    lim = p.get("limit")
    if lim is not None and not (isinstance(lim, int) and 0 < lim): raise PlanError("format", "行数上限不合法")
    return p
