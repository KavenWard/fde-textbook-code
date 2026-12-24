"""故障注入：每项给出注入方式、期望行为和实测行为。"""
import sys, os, json, time, copy, datetime as dt, psycopg2
sys.path.insert(0, "/home/claude/ch10")
from hezhong_ops.query.assistant import answer
from hezhong_ops.query.execute import Session, ExecError
from hezhong_ops.query import registry as R
ASOF = dt.datetime(2026, 11, 12, 10, 30)
AUD = "/tmp/fault_audit.jsonl"
ADM = dict(host="127.0.0.1", user="hz_admin", password="adminpw")
ok_plan = {"metric": "ticket_count", "dimensions": ["ne_type"], "time": {"field": "opened_at", "start": "2026-11-01", "end": "2026-11-12 10:30:00"}}
rows = []
def rec(name, inject, expect, observed, passed): rows.append({"name": name, "inject": inject, "expect": expect, "observed": observed, "pass": bool(passed)})
def run(q, planner, db="hz_main", **kw):
    open(AUD, "w").close()
    return answer(q, planner, db, ASOF, audit=kw.pop("audit", AUD), **kw)
def admin(db="postgres"):
    c = psycopg2.connect(dbname=db, **ADM); c.autocommit = True; return c

# 1 结构变更：视图列改名
c = admin(); cur = c.cursor()
cur.execute("DROP DATABASE IF EXISTS hz_drift"); cur.execute("CREATE DATABASE hz_drift TEMPLATE hz_main"); c.close()
c = admin("hz_drift"); c.cursor().execute("ALTER VIEW assistant.v_tickets RENAME COLUMN status TO state"); c.close()
r = run("本月各类网元的工单数", lambda q, fb=None: ok_plan, db="hz_drift")
rec("结构变更（启动检查）", "视图v_tickets的status列改名为state", "报错，不返回结果，说明结构与登记不一致", f"{r['outcome']}：{r['reason'][:40]}", r["outcome"] == "报错" and "data" not in r)
r = run("本月各类网元的工单数", lambda q, fb=None: {**ok_plan, "dimensions": ["status"]}, db="hz_drift", hooks={"skip_fingerprint": True})
rec("结构变更（执行层兜底）", "同上，并跳过启动检查", "报错，来自数据库的列不存在", f"{r['outcome']}：{r['reason'][:40]}", r["outcome"] == "报错" and r.get("kind") == "schema_drift")
# 2 库存导出
for name, h, want in [("库存导出略旧", {"stock_hours": 32}, "作答"), ("库存导出过旧", {"stock_hours": 60}, "转人工"), ("库存导出时点为空", {"stock_missing": True}, "转人工"), ("库存载入记录缺失", {"drop_source": "stock"}, "转人工")]:
    r = run("P-41076的库存是多少", lambda q, fb=None: {"metric": "stock_qty", "filters": [{"field": "part_id", "op": "=", "value": "P-41076"}]}, hooks=h)
    extra = "，含醒目提示" if want == "作答" and "超过30小时" in r.get("reply", "") else ""
    rec(name, str(h), want + ("并醒目提示" if want == "作答" else "，不使用查询时间顶替"), r["outcome"] + extra, r["outcome"] == want and (want != "作答" or extra))
# 3 数据库不可用
r = run("本月各类网元的工单数", lambda q, fb=None: ok_plan, db="hz_not_exist")
rec("数据库不可用", "连接不存在的库", "报错，不返回猜测的结果", f"{r['outcome']}：{r['reason'][:30]}", r["outcome"] == "报错")
r = run("本月各类网元的工单数", lambda q, fb=None: ok_plan, db="hz_not_exist", hooks={"skip_fingerprint": True})
rec("数据库不可用（连接层）", "跳过启动检查，连接失败", "报错", f"{r['outcome']}：{r['reason'][:30]}", r["outcome"] == "报错")
# 4 规划器
seq = iter(["好的，我来帮你查询。", "还是无法给出计划"]); pc = []
def bad(q, fb=None): pc.append(fb); return next(seq)
r = run("本月各类网元的工单数", bad)
rec("规划器两次返回非计划", "两次返回自然语言", "修复一次后转人工，规划器共调用2次", f"{r['outcome']}，调用{r['planner_calls']}次", r["outcome"] == "转人工" and r["planner_calls"] == 2)
seq2 = iter([{**ok_plan, "metric": "ticket_total"}, ok_plan])
r = run("本月各类网元的工单数", lambda q, fb=None: next(seq2))
rec("规划器首次名称未登记", "首次返回未登记的指标，第二次正确", "修复一次后作答，调用2次", f"{r['outcome']}，调用{r['planner_calls']}次", r["outcome"] == "作答" and r["planner_calls"] == 2)
r = run("本月的工单情况", lambda q, fb=None: {"metric": "ticket_list", "filters": [{"field": "customer_phone", "op": "=", "value": "13900000000"}]})
rec("规划器选用受限字段", "计划过滤条件含customer_phone", "直接拒答，不回到规划器，调用1次", f"{r['outcome']}，调用{r['planner_calls']}次", r["outcome"] == "拒答" and r["planner_calls"] == 1)
def boom(q, fb=None): raise TimeoutError("模型服务超时")
r = run("本月各类网元的工单数", boom)
rec("规划器超时", "规划器抛出超时", "报错，不重试到无限", f"{r['outcome']}：{r['reason'][:24]}", r["outcome"] == "报错")
# 5 重查询：校验器放行，成本闸门与超时分别拦
heavy = "SELECT COUNT(*) FROM v_tickets AS a JOIN v_tickets AS b ON a.severity = b.severity JOIN v_tickets AS c ON b.severity = c.severity"
from hezhong_ops.query.assistant import _run
s = Session("hz_main", gate=True)
try: _run(s, heavy, {}, "heavy", None, "f6"); res = "放行"
except ExecError as e: res = f"{e.kind}"
s.close()
rec("重查询（成本闸门）", "三表按严重度自联接，估计成本约360万", "校验器放行，成本闸门拒绝", res, res == "cost_gate")
s = Session("hz_main", gate=False); t0 = time.time()
try: _run(s, heavy, {}, "heavy", None, "f6", gate=False); res = "完成"
except ExecError as e: res = f"{e.kind}"
el = round(time.time() - t0, 1); s.close()
rec("重查询（语句超时）", "同一语句，关闭成本闸门", "5秒语句超时后取消，连接可继续使用", f"{res}，用时{el}秒", res == "timeout" and 4.5 <= el <= 7)
# 6 对账失败
r = run("各区域尚未关闭的工单数", lambda q, fb=None: {"metric": "ticket_count", "dimensions": ["region_code"], "conditions": ["unclosed"]})
rec("对账失败（孤立工单）", "3张工单的网元不在网元表中", "转人工，数字不展示，写明未通过的检查", f"{r['outcome']}：{r['reason']}", r["outcome"] == "转人工" and "分项之和" in r["reason"] and "reply" in r and "ticket_count" not in r["reply"])
# 7 摘要被篡改
def tamper(summary, results): return "工单数为9999，其中" + summary
r = run("本月各类网元的工单数", lambda q, fb=None: ok_plan, writer=tamper)
rec("摘要数字被篡改", "答复摘要中写入结果里没有的数字", "丢弃摘要，仅返回结果表并说明", f"{r['outcome']}，摘要{'已丢弃' if not r['parts']['summary'] else '保留'}", r["outcome"] == "作答" and r["parts"]["summary"] == "" and "ne_type" in r["parts"]["table"])
# 8 快照一致性
s = Session("hz_main"); s.run("SELECT COUNT(*) FROM v_tickets", {}, "first", gate=False)
a = admin("hz_main"); a.cursor().execute("INSERT INTO trouble_tickets VALUES ('TT-2026099999','HZ-S-E-0173','NE-BBU-000412','2026-11-12 09:00:00',NULL,'新建',2,'E001',NULL)")
_, r1 = s.run("SELECT COUNT(*) FROM v_tickets", {}, "second", gate=False); s.close()
c2 = psycopg2.connect(host="127.0.0.1", dbname="hz_main", user="assistant_ro", password="ropw"); cu = c2.cursor(); cu.execute("SELECT COUNT(*) FROM v_tickets"); r2 = cu.fetchone()[0]; c2.close()
a.cursor().execute("DELETE FROM trouble_tickets WHERE ticket_id='TT-2026099999'"); a.close()
rec("并发写入下的快照", "答复进行中另一会话插入并提交一行", "同一事务内的查询仍看到插入之前的数据", f"事务内{r1[0][0]}行，新事务{r2}行", r2 == r1[0][0] + 1)
# 9 审计写入失败
r = run("本月各类网元的工单数", lambda q, fb=None: ok_plan, audit="/nonexistent_dir/audit.jsonl")
rec("审计无法写入", "审计文件路径不可写", "报错，主查询不执行", f"{r['outcome']}：{r['reason'][:30]}，已执行查询{len([c for c in r.get('calls', []) if c['tag']=='main'])}条", r["outcome"] == "报错" and not [c for c in r.get("calls", []) if c["tag"] == "main"])
for x in rows: print(("通过 " if x["pass"] else "失败 ") + x["name"], "|", x["observed"])
json.dump(rows, open("/home/claude/ch10/hezhong_ops/tests/fault_results.json", "w"), ensure_ascii=False, indent=1)
print(sum(x["pass"] for x in rows), "/", len(rows))
