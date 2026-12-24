"""变体检验：对每个已登记的错误写法生成变体，看两份快照能否把它与参考结果区分开。"""
import sys, copy, json
sys.path.insert(0, "/home/claude/ch10")
from hezhong_ops.evals import runner as R, samples as SM
from hezhong_ops.evals.compare import compare
from hezhong_ops.query.compile import compile_plan
from hezhong_ops.query.execute import Session

MUT = [
 ("M1 按行计数，不去重", lambda s: s.replace("COUNT(DISTINCT t.ticket_id)", "COUNT(t.ticket_id)")),
 ("M2 窗口终点取闭区间", lambda s: s.replace("< %(t_end)s", "<= %(t_end)s")),
 ("M3 窗口起点取开区间", lambda s: s.replace(">= %(t_start)s", "> %(t_start)s")),
 ("M4 排序缺少主键次序", lambda s: s.replace(", t.ticket_id\nLIMIT", "\nLIMIT")),
 ("M5 列表不去重", lambda s: s.replace("SELECT DISTINCT", "SELECT")),
 ("M5b 列表不去重且无主键次序", lambda s: s.replace("SELECT DISTINCT", "SELECT").replace(", t.ticket_id\nLIMIT", "\nLIMIT")),
 ("M6 等备件两种口径混用", lambda s: s.replace("p.part_status = %(c_wait)s", "p.part_status IN (%(c_wait)s, %(c_wait2)s)")),
]

def run():
    S = [s for s in R.load_samples() if s["plan"] and s["outcome"] == "作答" and s["found"] and s["kind"] in ("list", "count") and not s["ref_variants"]]
    res = {m[0]: {"applicable": 0, "main": 0, "trap": 0, "trap_only": 0, "neither": 0, "ids": []} for m in MUT}
    refs = {db: R.ref_results(S, db) for db in R.DBS}
    sess = {db: Session(db, gate=False) for db in R.DBS}
    for s in S:
        p = copy.deepcopy(s["plan"])
        try: c = compile_plan(p, SM.ASOF, s["calibers"] or None)
        except Exception: continue
        for name, fn in MUT:
            sql2 = fn(c["sql"])
            if sql2 == c["sql"]: continue
            diff = {}
            for db in R.DBS:
                try:
                    cols, rows = sess[db].run(sql2, c["params"], "mut", gate=False)
                except Exception as e:
                    sess[db].conn.rollback(); diff[db] = True; continue
                ref = refs[db][s["id"]]
                if s["kind"] == "list":
                    (rc, rr), _ = ref; ok, _ = compare(cols, rows[:c["meta"]["limit"]], rc, rr, True)
                else:
                    rc, rr = ref; ok, _ = compare(cols, rows, rc, rr, False)
                diff[db] = not ok
            r = res[name]; r["applicable"] += 1
            r["main"] += diff["hz_main"]; r["trap"] += diff["hz_trap"]
            r["trap_only"] += (diff["hz_trap"] and not diff["hz_main"]); r["neither"] += (not diff["hz_trap"] and not diff["hz_main"])
    for s in sess.values(): s.close()
    return res

if __name__ == "__main__":
    res = run()
    print(f"{'变体':<28}{'适用样本':>8}{'主快照区分':>10}{'陷阱快照区分':>12}{'仅陷阱区分':>10}{'均未区分':>8}")
    for k, v in res.items(): print(f"{k:<28}{v['applicable']:>8}{v['main']:>10}{v['trap']:>12}{v['trap_only']:>10}{v['neither']:>8}")
    json.dump(res, open("/home/claude/ch10/hezhong_ops/evals/mutant_results.json", "w"), ensure_ascii=False, indent=1)
