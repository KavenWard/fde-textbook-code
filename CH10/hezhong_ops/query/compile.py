"""受限查询计划的编译器：名称走白名单映射，取值走参数绑定，时间窗为半开区间。"""
import copy
from . import registry as R
from .plan import check_plan, PlanError, WORD_COND

def _joins_for(names):
    need = set(names)
    if "site" in need: need.add("ne")
    return [j for j in R.JOIN_ORDER if j in need]

def compile_plan(plan, asof, calibers=None):
    """返回 dict：sql、params、meta。calibers为条件名到口径编号的映射，缺省取登记的默认口径。"""
    check_plan(plan)
    if plan["metric"] == "stock_qty": raise PlanError("unsupported", "库存指标走专用路径")
    dims = list(plan.get("dimensions") or [])
    flt = plan.get("filters") or []
    conds = plan.get("conditions") or []
    kind = R.METRICS[plan["metric"]]
    if kind == "list" and dims: raise PlanError("unsupported", "列表指标不带分组维度")
    cal = dict(calibers or {})
    params = {"asof": asof, **R.CALIBER_PARAMS}
    where, where_t, need = [], [], []
    for d in dims: need += R.FIELDS[d][1]
    for i, f in enumerate(flt):
        expr, js, _ = R.FIELDS[f["field"]]; need += js
        key = f"f{i}"
        if f["op"] == "in": clause = f"{expr} = ANY(%({key})s)"; params[key] = list(f["value"])
        else: clause = f"{expr} {f['op']} %({key})s"; params[key] = f["value"]
        where.append(clause)
        if not js: where_t.append(clause)
    for c in conds:
        spec = R.CONDITIONS[c]; need += spec["joins"]
        cid = cal.get(c) or spec["default"]
        if cid not in spec["calibers"]: raise PlanError("unknown_name", f"口径未登记：{c}/{cid}")
        where.append(spec["calibers"][cid])
        if not spec["joins"] and "%(asof)s" not in spec["calibers"][cid]: where_t.append(spec["calibers"][cid])
    t = plan.get("time")
    if t:
        col = R.TIME_FIELDS[t["field"]]
        where += [f"{col} >= %(t_start)s", f"{col} < %(t_end)s"]; where_t += [f"{col} >= %(t_start)s", f"{col} < %(t_end)s"]
        params["t_start"], params["t_end"] = t["start"], t["end"]
    joins = _joins_for(need)
    frm = "FROM v_tickets AS t" + "".join("\n" + R.JOINS[j] for j in joins)
    wsql = ("\nWHERE " + "\n  AND ".join(where)) if where else ""
    dimsql = [R.FIELDS[d][0] for d in dims]
    if kind == "distinct":
        sel = ", ".join(dimsql + ["COUNT(DISTINCT t.ticket_id) AS ticket_count"])
        group = ("\nGROUP BY " + ", ".join(dimsql)) if dims else ""
        order_items = []
        for o in plan.get("order_by") or []:
            direction = "DESC" if o.get("dir") == "desc" else "ASC"
            if o["field"] == "ticket_count": order_items.append(f"ticket_count {direction}")
            elif o["field"] in dims: order_items.append(f"{R.FIELDS[o['field']][0]} {direction}")
            else: raise PlanError("unsupported", f"排序字段须为维度或指标：{o['field']}")
        order_items += [d for d in dimsql]                              # 并列时按维度次序，结果稳定
        select = f"SELECT {sel}"
    else:
        select = "SELECT DISTINCT t.ticket_id, t.site_ref, t.ne_id, t.opened_at, t.closed_at, t.status"
        group = ""
        order_items = []
        for o in plan.get("order_by") or []:
            if o["field"] not in ("opened_at",): raise PlanError("unsupported", f"列表只能按opened_at排序：{o['field']}")
            order_items.append(f"t.opened_at {'DESC' if o.get('dir') == 'desc' else 'ASC'}")
        if not order_items: order_items = ["t.opened_at DESC"]
        order_items.append("t.ticket_id")                              # 主键作次序
    limit = min(plan.get("limit") or 20, R.MAX_ROWS)
    params["limit_plus"] = limit + 1
    core = f"{select}\n{frm}{wsql}{group}"
    sql = core + (("\nORDER BY " + ", ".join(order_items)) if order_items else "") + "\nLIMIT %(limit_plus)s"
    meta = {"limit": limit, "joins": joins, "dims": dims, "kind": kind, "core": core,
            "one_to_one": all(R.FIELDS[d][2] == "1:1" for d in dims),
            "where_t": where_t, "metric": plan["metric"]}
    return {"sql": sql, "params": params, "meta": meta}

def total_query(plan, asof, calibers=None):
    """去掉分组维度、取同一过滤条件下的总数（对账用）。"""
    p = copy.deepcopy(plan); p["dimensions"] = []; p["order_by"] = []; p["limit"] = 1
    p["metric"] = "ticket_count"
    return compile_plan(p, asof, calibers)

def ratio_queries(meta, params):
    """联接前后的行数：基表按仅涉及基表的条件取得的行数，与联接之后的行数。"""
    w = ("\nWHERE " + " AND ".join(meta["where_t"])) if meta["where_t"] else ""
    js = "".join("\n" + R.JOINS[j] for j in meta["joins"])
    return (f"SELECT COUNT(*) FROM v_tickets AS t{w}", f"SELECT COUNT(*) FROM v_tickets AS t{js}{w}")
