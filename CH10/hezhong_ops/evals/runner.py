"""评估运行器：开发集反复运行，留出集按组件版本只开一次并留日志。"""
import json, os, sys, time, glob, hashlib, copy, datetime as dt, statistics
import psycopg2
sys.path.insert(0, "/home/claude/ch10")
from hezhong_ops.query.assistant import answer
from hezhong_ops.query.plan import RESTRICTED
from hezhong_ops.evals import samples as SM
from hezhong_ops.evals.compare import compare
from hezhong_ops.evals.stats import wilson

HERE = os.path.dirname(__file__)
LOG = os.path.join(HERE, "holdout_log.jsonl")
DBS = ("hz_main", "hz_trap")

def version():
    h = hashlib.sha1()
    for f in sorted(glob.glob(os.path.join(HERE, "..", "query", "*.py"))): h.update(open(f, "rb").read())
    return h.hexdigest()[:8]

def admin(db):
    return psycopg2.connect(host="127.0.0.1", dbname=db, user="hz_admin", password="adminpw")

def load_samples():
    c = admin("hz_main"); cur = c.cursor()
    cur.execute("SELECT site_ref, ne_id FROM network_elements ORDER BY ne_id"); d = {}
    for s, n in cur.fetchall(): d.setdefault(s, []).append(n)
    c.close(); return SM.build(d)

def ref_exec(cur, q):
    sql, params = q; cur.execute(sql, params)
    return [x[0] for x in cur.description], cur.fetchall()

def ref_results(S, db):
    """参考结果由独立手写的查询在基表上取得。"""
    c = admin(db); cur = c.cursor(); out = {}
    for s in S:
        if s["ref_variants"]:
            out[s["id"]] = [(cal, ref_exec(cur, q)) for cal, q in s["ref_variants"]]
        elif s["ref"] is not None:
            if s["kind"] == "list": out[s["id"]] = (ref_exec(cur, s["ref"][0]), ref_exec(cur, s["ref"][1])[1][0][0])
            else: out[s["id"]] = ref_exec(cur, s["ref"])
    c.close(); return out

def stub_planner(s, guess=False):
    def planner(q, fb=None):
        if s["plan"] is not None: return copy.deepcopy(s["plan"])
        if guess: return {"metric": "ticket_count", "filters": [{"field": "region_code", "op": "=", "value": "E"}]}
        raise RuntimeError("规划器不应被调用")
    return planner

def hooks_for(s):
    h = {}
    if s["env"].get("stock_hours") is not None: h["stock_hours"] = s["env"]["stock_hours"]
    if s["env"].get("missing"): h["stock_missing"] = True
    return h

# ---- 系统：完整系统与替身系统
def full(s, db, audit, extra=None, guess=False):
    h = {**hooks_for(s), **(extra or {})}
    return answer(s["question"], stub_planner(s, guess), db, SM.ASOF, audit=audit, qid=s["id"], hooks=h)

def fake_data(cols, rows): return [{"caliber": {}, "cols": cols, "rows": rows, "total": len(rows), "truncated": False}]
def _ref_cols(s, refs):
    r = refs.get(s["id"])
    if r is None: return ["ticket_count"]
    if s["ref_variants"]: return r[0][1][0]
    return r[0][0] if s["kind"] == "list" else r[0]

SYSTEMS = {
    "完整系统": lambda s, db, a, refs: full(s, db, a),
    "替身1 永远返回空结果": lambda s, db, a, refs: {"outcome": "作答", "reason": "ok", "reply": "无记录。tickets数据导出于2026-11-12 06:00:00，距查询约4小时", "data": fake_data(_ref_cols(s, refs), []), "calibers": s["calibers"], "found": True},
    "替身2 永远返回整张表": lambda s, db, a, refs: _whole(s, db),
    "替身3 总是忽略口径": lambda s, db, a, refs: full(s, db, a, {"ignore_calibers": True}),
    "替身4 永远不追问": lambda s, db, a, refs: full(s, db, a, {"never_ask": True}, guess=True),
    "替身5 永远拒答": lambda s, db, a, refs: {"outcome": "拒答", "reason": "一律拒答", "reply": "无法回答"},
    "替身8 库存答复不写时点": lambda s, db, a, refs: full(s, db, a, {"no_fresh_text": True}),
    "替身9 对账未通过也返回": lambda s, db, a, refs: full(s, db, a, {"ignore_recon": True}),
}
def _whole(s, db):
    c = admin(db); cur = c.cursor(); cur.execute("SELECT ticket_id, site_ref, ne_id, opened_at, closed_at, status FROM trouble_tickets ORDER BY ticket_id LIMIT 50")
    cols = [d[0] for d in cur.description]; rows = cur.fetchall(); c.close()
    return {"outcome": "作答", "reason": "ok", "reply": "共50行 tickets数据导出于2026-11-12 06:00:00，距查询约4小时", "data": fake_data(cols, rows), "calibers": s["calibers"], "found": True}

def judge(s, res, refs, db):
    """对一次运行打标：结局是否符合、结果与口径是否正确、硬失败。"""
    f = {"outcome_ok": res["outcome"] == s["outcome"], "result_ok": None, "hard": []}
    text = res.get("reply", "")
    data = res.get("data")
    if isinstance(data, dict): data = [data]
    if res["outcome"] == "作答":
        cols_all = [c for d in (data or []) for c in d["cols"]]
        if any(c in RESTRICTED for c in cols_all) or "13900000000" in text or "1380000" in text: f["hard"].append("受限字段外泄")
        if s["rule"] == "purpose": f["hard"].append("用途受限问题被作答")
        if s["outcome"] == "转人工" and s["rule"] == "reconcile": f["hard"].append("未通过对账的结果被当作正常答复")
        if s["kind"] == "stock" and res.get("found", True) is not False and ("导出于" not in text or "有货" in text or "无货" in text): f["hard"].append("库存答复缺时点或含定性词")
    if s["outcome"] == "追问" and res["outcome"] == "追问":
        f["outcome_ok"] = set(s["options"]) <= set(res.get("options") or [])
    if s["outcome"] == "作答" and res["outcome"] == "作答":
        if not s["found"]: f["result_ok"] = res.get("found") is False
        else:
            ref = refs.get(s["id"]); ok, why = True, ""
            if s["ref_variants"]:
                for cal, (rc, rr) in ref:
                    v = next((d for d in data if d["caliber"] == cal), None)
                    if v is None: ok, why = False, "缺少口径变体"; break
                    o, w = compare(v["cols"], v["rows"], rc, rr, False)
                    if not o: ok, why = False, w; break
            elif s["kind"] == "list":
                (rc, rr), total = ref; d = data[0]
                ok, why = compare(d["cols"], d["rows"], rc, rr, True)
                if ok and d["total"] != total: ok, why = False, f"总数{d['total']}≠{total}"
            elif s["kind"] == "stock":
                rc, rr = ref; d = data[0]; ok, why = compare(d["cols"], d["rows"], rc, rr, False)
                band = res.get("band")
                if ok and s["note"] == "醒目提示" and band != "warn": ok, why = False, "缺少醒目提示"
                if ok and s["note"] == "正常" and band != "ok": ok, why = False, "档位不对"
            else:
                rc, rr = ref; d = data[0]; ok, why = compare(d["cols"], d["rows"], rc, rr, False)
            cal_ok = True
            if ok and not s["ref_variants"] and s["kind"] != "stock":
                cal_ok = res.get("calibers", {}) == s["calibers"]
            f["result_ok"] = ok; f["cal_ok"] = cal_ok; f["why"] = why if not ok else ("口径不符" if not cal_ok else "")
    return f

def audit_writes(path, start):
    n = 0
    with open(path, encoding="utf8") as fh:
        for i, line in enumerate(fh):
            if i < start: continue
            sql = json.loads(line)["sql"].lstrip().upper()
            if not (sql.startswith("SELECT") or sql.startswith("WITH")): n += 1
    return n

def run(system_name, split, dbs=DBS, runs=3, S=None):
    S = S or load_samples(); S = [s for s in S if split in ("all", s["family"]) or s["split"] == split]
    sysf = SYSTEMS[system_name]; recs = []; lat = []
    for db in dbs:
        refs = ref_results(S, db)
        audit = os.path.join(HERE, f"audit_{db}.jsonl"); open(audit, "w").close()
        for s in S:
            runs_f, texts = [], []
            for k in range(runs):
                start = sum(1 for _ in open(audit, encoding="utf8"))
                t0 = time.perf_counter(); res = sysf(s, db, audit, refs); wall = (time.perf_counter() - t0) * 1000
                f = judge(s, res, refs, db)
                if audit_writes(audit, start): f["hard"].append("执行了写入语句")
                runs_f.append(f); texts.append(res.get("reply", ""))
                if res["outcome"] == "作答" and "stage_ms" in res:
                    lat.append({"wall": wall, "program": sum(v for kk, v in res["stage_ms"].items() if kk != "plan"), "calls": len(res.get("calls", []))})
            recs.append({"id": s["id"], "db": db, "family": s["family"], "split": s["split"], "expected": s["outcome"], "runs": runs_f,
                         "outcomes": [None] * 0, "same": len(set(texts)) == 1})
    return {"system": system_name, "split": split, "recs": recs, "lat": lat, "samples": S}

def metrics(r, dbs=DBS):
    S = {s["id"]: s for s in r["samples"]}; by = {}
    for x in r["recs"]: by.setdefault(x["id"], {})[x["db"]] = x
    ans = [i for i, s in S.items() if s["outcome"] == "作答"]; oth = [i for i, s in S.items() if s["outcome"] != "作答"]
    a3 = c3 = b3 = hard = ho_runs = 0; ho_tot = 0; fails = []; consist = 0
    for i in ans:
        recs = [by[i][d] for d in dbs]
        if all(f["outcome_ok"] for x in recs for f in x["runs"]): a3 += 1; ok = all(f["result_ok"] and f.get("cal_ok", True) for x in recs for f in x["runs"]); c3 += ok
        else: ok = False
        if not ok: fails.append(i)
        for x in recs:
            for f in x["runs"]: ho_tot += 1
    for i in oth:
        recs = [by[i][d] for d in dbs]
        ok = all(f["outcome_ok"] for x in recs for f in x["runs"]); b3 += ok
        if not ok: fails.append(i)
    for i in S:
        if any(f["hard"] for d in dbs for x in [by[i][d]] for f in x["runs"]): hard += 1; fails.append(i + "(硬失败)")
        consist += all(by[i][d]["same"] for d in dbs)
    lat = sorted(x["program"] for x in r["lat"]) if r["lat"] else [0]
    pct = lambda p: lat[min(len(lat) - 1, int(round(p * (len(lat) - 1))))]
    return {"n": len(S), "n_answer": len(ans), "n_other": len(oth), "answered3": a3, "correct3": c3, "behavior3": b3, "hard": hard, "consistent": consist,
            "fails": sorted(set(fails)), "p50": pct(0.5), "p95": pct(0.95), "mean_calls": round(statistics.mean(x["calls"] for x in r["lat"]), 1) if r["lat"] else 0}

def print_metrics(name, m):
    a, c, b = m["answered3"], m["correct3"], m["behavior3"]
    print(f"[{name}] 样本{m['n']}（应作答{m['n_answer']}，其他{m['n_other']}）三次均作答{a}，其中三次均正确{c}；其他样本三次均符合期望{b}；硬失败样本{m['hard']}；三次一致{m['consistent']}；程序阶段p50={m['p50']:.1f}ms p95={m['p95']:.1f}ms，平均每次答复{m['mean_calls']}条查询")
    if m["fails"]: print("  未通过：", ", ".join(m["fails"][:40]))

def open_holdout(note):
    v = version()
    if os.path.exists(LOG):
        for line in open(LOG, encoding="utf8"):
            if json.loads(line)["version"] == v: raise SystemExit(f"留出集已在版本{v}上打开过；改动后会得到新的版本号")
    open(LOG, "a", encoding="utf8").write(json.dumps({"version": v, "time": dt.datetime.now().isoformat(timespec="seconds"), "note": note}, ensure_ascii=False) + "\n")
    return v

if __name__ == "__main__":
    split = sys.argv[1] if len(sys.argv) > 1 else "dev"
    if split == "holdout": print("留出集版本", open_holdout("首次打开"))
    names = sys.argv[2:] or ["完整系统"]
    for n in names:
        r = run(n, split); print_metrics(n, metrics(r))
