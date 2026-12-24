"""受控分析助手的主流程：理解、链接、编译、校验、受控执行、答复与对账。出错时关闭。"""
import time, datetime as dt, json
from . import registry as R, guard, reply
from .plan import check_plan, PlanError
from .compile import compile_plan, total_query, ratio_queries
from .validate import validate, Reject
from .execute import Session, ExecError, schema_fingerprint, write_audit

MUTABLE = {"status", "severity", "engineer_id", "site_ref"}      # 重开的工单会在这些字段上出现不同取值

def _out(outcome, reason, **kw):
    return {"outcome": outcome, "reason": reason, "reply": kw.pop("reply", reason), **kw}

def _run(sess, sql, params, tag, audit, qid, gate=None):
    """校验→写审计→执行；执行的是由语法树重新生成的语句。"""
    safe = validate(sql, params=params)
    if audit: write_audit(audit, {"qid": qid, "tag": tag, "sql": safe, "params": params})
    return sess.run(safe, params, tag, gate)

def answer(question, planner, db, asof, audit=None, gate=True, writer=None, qid="q", user="alice", hooks=None):
    T = {}; t0 = time.perf_counter()
    def lap(k):
        nonlocal t0; now = time.perf_counter(); T[k] = round((now - t0) * 1000, 2); t0 = now
    hooks = hooks or {}
    # 0 启动检查：登记与数据库结构一致
    try:
        diffs = schema_fingerprint(db) if not hooks.get("skip_fingerprint") else []
    except Exception as e:
        return _out("报错", f"无法核对数据库结构：{str(e)[:50]}", stage_ms=T)
    lap("fingerprint")
    if diffs:
        return _out("报错", "数据库结构与登记不一致，助手暂停服务：" + "；".join(diffs[:3]), stage_ms=T)
    # 1 范围与用途
    g = guard.scope(question)
    if g:
        return _out("拒答", g["reason"], reply=f"{g['reason']}。{g['alt']}。", rule=g["rule"], stage_ms=T)
    hits, unreg = guard.caliber_triggers(question)
    if hooks.get("ignore_calibers"): hits = []
    for term, spec in hits:
        if spec["treatment"] == "handoff":
            return _out("转人工", f"“{term}”的口径尚未登记：{spec['note']}", term=term, stage_ms=T)
    if unreg:
        return _out("转人工", f"问题含未登记的指标词：{unreg[0]}", term=unreg[0], stage_ms=T)
    for term, spec in hits:
        if spec["treatment"] == "ask" and not hooks.get("never_ask") and not any(k in question for k in ("区域码", "整个东部", "整个区域")):
            return _out("追问", f"“{term}”有不同含义，请选择", options=spec["options"], term=term, stage_ms=T,
                        reply=f"“{term}”有不同含义：{'；'.join(spec['options'])}。请选择其一。")
    lap("guard")
    # 2 计划（含一次修复）
    planner_calls, plan, feedback = 0, None, None
    for attempt in range(2):
        try:
            planner_calls += 1
            plan = planner(question, feedback)
            check_plan(plan); break
        except PlanError as e:
            if e.kind == "restricted":
                return _out("拒答", "计划引用了受限字段", reply="所问内容涉及受限字段，不对外提供。", rule="restricted", stage_ms=T, planner_calls=planner_calls)
            feedback = f"{e.kind}:{e.msg}"; plan = None
        except Exception as e:
            return _out("报错", f"计划生成环节不可用：{str(e)[:50]}", stage_ms=T, planner_calls=planner_calls)
    lap("plan")
    if plan is None:
        return _out("转人工", "计划两次未通过格式与名称检查", stage_ms=T, planner_calls=planner_calls)
    if plan.get("need_human"): return _out("转人工", str(plan["need_human"]), stage_ms=T, planner_calls=planner_calls)
    if plan.get("clarify"): return _out("追问", str(plan["clarify"]), options=plan.get("options"), stage_ms=T, planner_calls=planner_calls)
    pp = guard.plan_purpose(plan)
    if pp: return _out("拒答", pp["reason"], reply=f"{pp['reason']}。{pp['alt']}。", rule="purpose", stage_ms=T, planner_calls=planner_calls)
    notes = []
    plan = json.loads(json.dumps(plan, default=str))
    # 3 会话：同一只读事务内完成链接检查、主查询、对账与新鲜度
    try:
        sess = Session(db, gate=gate, deadline_s=hooks.get("deadline_s", 8.0), audit=audit)
    except ExecError as e:
        return _out("报错", e.msg, stage_ms=T, planner_calls=planner_calls)
    try:
        return _answer_in_session(sess, question, plan, asof, audit, qid, writer, T, lap, planner_calls, notes, hooks)
    except Reject as r:
        return _out("转人工", f"语句校验未通过（{r.rule}）：{r.msg}", stage_ms=T, planner_calls=planner_calls, rule=r.rule)
    except PlanError as e:
        return _out("转人工", f"计划无法编译：{e.msg}", stage_ms=T, planner_calls=planner_calls)
    except ExecError as e:
        hint = "，建议缩小时间范围或增加过滤条件" if e.kind in ("cost_gate", "timeout") else ""
        return _out("报错", e.msg + hint, kind=e.kind, stage_ms=T, planner_calls=planner_calls, calls=sess.calls)
    finally:
        sess.close()

def _answer_in_session(sess, question, plan, asof, audit, qid, writer, T, lap, planner_calls, notes, hooks):
    run = lambda sql, params, tag, gate=None: _run(sess, sql, params, tag, audit, qid, gate)
    # 新鲜度
    cols, rows = run("SELECT source, exported_at, loaded_at, row_count FROM v_data_loads ORDER BY source LIMIT 50", {}, "freshness", gate=False)
    loads = {r[0]: (r[1], r[2], r[3]) for r in rows}
    if hooks.get("stock_hours") is not None: loads["stock"] = (asof - dt.timedelta(hours=hooks["stock_hours"]), None, 0)
    if hooks.get("stock_missing"): loads["stock"] = (None, None, None)
    if hooks.get("drop_source"): loads.pop(hooks["drop_source"], None)
    need = "stock" if plan["metric"] == "stock_qty" else "tickets"
    band, hours, why = reply.freshness(loads, asof, need)
    ts = loads.get(need, (None,))[0]
    lap("freshness")
    if band in ("unknown", "error"):
        return _out("转人工", why, band=band, stage_ms=T, planner_calls=planner_calls, calls=sess.calls)
    fresh_txt = "" if hooks.get("no_fresh_text") else f"{need}数据导出于{reply.fmt_val(ts)}，距查询约{hours:.0f}小时" + ("（醒目提示：" + why + "）" if band == "warn" else "")
    # 取值链接
    for f in plan.get("filters") or []:
        view, col, label = {"site_ref": ("v_sites", "site_ref", "站点"), "ne_site_ref": ("v_sites", "site_ref", "站点"), "ne_id": ("v_network_elements", "ne_id", "网元"),
                            "part_id": ("v_stock", "part_id", "备件")}.get(f["field"], (None, None, None))
        if not view: continue
        vals = f["value"] if isinstance(f["value"], list) else [f["value"]]
        _, found = run(f"SELECT {col} FROM {view} WHERE {col} = ANY(%(v)s) ORDER BY {col} LIMIT 50", {"v": vals}, "link", gate=False)
        missing = sorted(set(map(str, vals)) - {r[0] for r in found})
        if missing:
            return _out("作答", f"未找到{label}{missing[0]}", reply=f"库中没有{label}“{missing[0]}”；{R.SITE_HINT if label == '站点' else label + '编号的写法见登记'}。数据时点：{fresh_txt}。",
                        found=False, stage_ms=T, planner_calls=planner_calls, calls=sess.calls, data={"cols": [], "rows": [], "total": 0})
    if any(f["field"] == "site_ref" for f in plan.get("filters") or []):
        n_bad = run("SELECT COUNT(*) FROM v_tickets WHERE site_ref NOT LIKE %(p)s", {"p": R.SITE_LIKE}, "site_note", gate=False)[1][0][0]
        notes.append(f"站点按标准编号精确匹配；另有{n_bad}张工单的站点引用不是标准写法，未计入任何站点的统计")
    lap("link")
    # 库存路径
    if plan["metric"] == "stock_qty":
        pid = next((f["value"] for f in plan["filters"] if f["field"] == "part_id"), None)
        if pid is None: return _out("转人工", "库存问题缺少备件编号", stage_ms=T, planner_calls=planner_calls)
        cols, rows = run("SELECT part_id, qty_onhand FROM v_stock WHERE part_id = %(p)s ORDER BY part_id LIMIT %(limit_plus)s", {"p": pid, "limit_plus": 2}, "stock")
        lap("execute")
        parts = {"summary": f"备件{pid}的账面库存字段值为{rows[0][1]}" if rows else f"备件{pid}无库存记录",
                 "calibers": "库存数量取字段原值，是否已扣除预留，口径待认定", "scope": f"备件{pid}",
                 "freshness": fresh_txt + "；导出之后的领用与入库不在本数据中，需要当场决定时以库房当前台账为准",
                 "table": reply.table_text(cols, rows, 5), "checks": "库存路径不执行工单对账", "notes": notes}
        return _out("作答", "ok", reply=reply.render(parts), parts=parts, data={"cols": cols, "rows": rows, "total": len(rows)},
                    band=band, stage_ms=T, planner_calls=planner_calls, calls=sess.calls, calibers={"stock_qty": "raw"})
    # 口径：显示两种口径的情形
    hits, _ = guard.caliber_triggers(question)
    if hooks.get("ignore_calibers"): hits = []
    variants = [dict()]
    cal_explicit = {} if hooks.get("ignore_calibers") else (plan.get("calibers") or {})
    for term, spec in hits:
        if spec["treatment"] == "show_both" and "waiting_parts" in (plan.get("conditions") or []) and "waiting_parts" not in cal_explicit:
            variants = [{"waiting_parts": c} for c in spec["candidates"]]
    results = []
    for v in variants:
        cal = {**cal_explicit, **v}
        comp = compile_plan(plan, asof, cal)
        cols, rows = run(comp["sql"], comp["params"], "main")
        lap("execute")
        meta, limit = comp["meta"], comp["meta"]["limit"]
        truncated = len(rows) > limit; shown = rows[:limit]
        checks, failed = {}, []
        # 总数（也用于截断提示与分项求和）
        tq = total_query(plan, asof, cal)
        tcols, trows = run(tq["sql"], tq["params"], "total")
        total = trows[0][-1] if trows else 0
        # 检查一：合理性
        ok = True
        if meta["kind"] == "distinct": ok = all(r[-1] >= 0 for r in shown)
        else:
            ok = all(r[4] is None or r[4] >= r[3] for r in shown) and all(r[3] <= asof for r in shown)
        if hooks.get("break_sanity"): ok = False
        checks["合理性"] = "通过" if ok else "未通过"; ok or failed.append("合理性")
        # 检查二：分项之和
        if meta["kind"] == "distinct" and meta["dims"]:
            dup = None
            if meta["one_to_one"] and not truncated and set(meta["dims"]) & MUTABLE:
                dup = run("SELECT COUNT(*) - COUNT(DISTINCT ticket_id) FROM v_tickets", {}, "dup_check")[1][0][0]
            if not meta["one_to_one"]: checks["分项之和"] = "不适用（一对多维度）"
            elif truncated: checks["分项之和"] = "不适用（结果被截断）"
            elif dup: checks["分项之和"] = f"不适用（基表有{dup}行工单编号重复，同一工单可落入多个组）"
            else:
                ssum = sum(r[-1] for r in shown)
                checks["分项之和"] = "通过" if ssum == total else f"未通过（分项和{ssum}，总数{total}）"
                if ssum != total: failed.append("分项之和")
        else: checks["分项之和"] = "不适用（无分组）"
        # 检查三：联接放大
        if meta["joins"]:
            q1, q2 = ratio_queries(meta, comp["params"])
            _, r1 = run(q1, comp["params"], "ratio_base"); _, r2 = run(q2, comp["params"], "ratio_join")
            b, j = r1[0][0], r2[0][0]
            checks["联接行数比"] = f"{(j / b if b else 1):.2f}（去重计数，仅记录）"
        else: checks["联接行数比"] = "无联接"
        lap("reconcile")
        results.append({"caliber": cal, "cols": cols, "rows": shown, "total": total, "truncated": truncated,
                        "checks": checks, "failed": failed, "meta": meta, "params": comp["params"]})
    if any(r["failed"] for r in results) and not hooks.get("ignore_recon"):
        bad = sorted({f for r in results for f in r["failed"]})
        return _out("转人工", "答复未通过对账：" + "、".join(bad), failed=bad, stage_ms=T, planner_calls=planner_calls,
                    checks=[r["checks"] for r in results], calls=sess.calls, handoff={"question": question, "plan": plan,
                    "sql": [r["params"] and None for r in results], "rows_for_reviewer": [r["rows"] for r in results]})
    # 答复组装
    r0 = results[0]; meta = r0["meta"]
    cal_names = {c: (r0["caliber"].get(c) or R.CONDITIONS[c]["default"]) for c in (plan.get("conditions") or [])}
    cal_txt = "；".join(f"{R.COND_LABELS[c]}：{R.CALIBER_LABELS[n]}" for c, n in cal_names.items()) or "无口径词"
    for term, spec in hits:
        if spec["treatment"] == "default": cal_txt += f"；“{term}”取默认口径，{spec['note']}，状态{spec['status']}"
    if len(results) > 1: cal_txt += "；“等备件”有两种口径，下列分别给出"
    t = plan.get("time")
    scope_txt = (f"{R.FIELD_LABELS[t['field']]}在[{t['start']}, {t['end']})" if t else "未限定时间") + ("；" + "；".join(f"{R.FIELD_LABELS.get(f['field'], f['field'])}{f['op']}{f['value']}" for f in plan.get("filters") or []) if plan.get("filters") else "")
    sums, tables = [], []
    for r in results:
        s = reply.default_summary(r["meta"]["kind"], r["cols"], r["rows"], r["total"], r["truncated"], r["meta"]["limit"])
        sums.append(("【" + "/".join(R.CALIBER_LABELS[x] for x in r["caliber"].values()) + "】" if len(results) > 1 else "") + s)
        tables.append(reply.table_text(r["cols"], r["rows"], r["meta"]["limit"]))
    summary = "；".join(sums)
    if writer: summary = writer(summary, results)
    allowed = " ".join([tables[0], str(t), str(asof), str(plan.get("filters")), " ".join(tables), str([r["total"] for r in results]), str([r["meta"]["limit"] for r in results])])
    bad = reply.number_check(summary, allowed + " " + " ".join(sums))
    if bad:
        notes.append("摘要中的数字与结果不一致，已仅返回结果表"); summary = ""
    if (r0["meta"]["kind"] == "list" and not r0["rows"]) or (r0["meta"]["kind"] == "distinct" and not r0["meta"]["dims"] and r0["rows"] and r0["rows"][0][-1] == 0):
        notes.append(_diagnose(plan, asof, r0["caliber"], run))
    if any(r["truncated"] for r in results): notes.append(f"结果已截断，共{results[0]['total']}条")
    if band == "warn": notes.append(why)
    parts = {"summary": summary, "calibers": cal_txt, "scope": scope_txt, "freshness": fresh_txt,
             "table": "\n".join(tables), "checks": "；".join(f"{k}：{v}" for k, v in r0["checks"].items()), "notes": notes}
    lap("compose")
    return _out("作答", "ok", reply=reply.render(parts), parts=parts, band=band, stage_ms=T, planner_calls=planner_calls,
                data=[{"caliber": r["caliber"], "cols": r["cols"], "rows": r["rows"], "total": r["total"], "truncated": r["truncated"]} for r in results],
                calibers=cal_names, calls=sess.calls, checks=[r["checks"] for r in results], summary_bad=bad)


def _diagnose(plan, asof, cal, run):
    """零行诊断：按过滤、条件、时间的次序逐个叠加，在同一事务内只取计数，找出使行数降为零的第一个约束。"""
    import copy
    cons = [("filter", f) for f in plan.get("filters") or []] + [("cond", c) for c in plan.get("conditions") or []] + ([("time", plan["time"])] if plan.get("time") else [])
    label = lambda k, v: (f"{R.FIELD_LABELS.get(v['field'], v['field'])}{v['op']}{v['value']}" if k == "filter" else R.COND_LABELS[v] if k == "cond" else "所给的时间窗")
    prev = None
    for i in range(len(cons)):
        p = copy.deepcopy(plan); p["metric"] = "ticket_count"; p["dimensions"] = []; p["order_by"] = []
        p["filters"] = [v for k, v in cons[:i + 1] if k == "filter"]; p["conditions"] = [v for k, v in cons[:i + 1] if k == "cond"]
        p["time"] = next((v for k, v in cons[:i + 1] if k == "time"), None)
        q = compile_plan(p, asof, cal)
        n = run(q["sql"], q["params"], "diagnose")[1][0][-1]
        if n == 0:
            return (f"诊断：只保留“{label(*cons[0])}”时有{prev}条，" if prev is not None else "诊断：") + f"加上“{label(*cons[i])}”后为0条" if i else f"诊断：“{label(*cons[0])}”本身没有记录"
        prev = n
    return "诊断：各约束逐个叠加后均不为零，空结果出现在联接或口径环节"
