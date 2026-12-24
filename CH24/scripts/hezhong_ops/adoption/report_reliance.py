"""命令行入口：依赖度量、橡皮图章信号、升降判定与推广闸门演示。python -m hezhong_ops.adoption.report_reliance
全部数据为合成的示意数据。"""
from . import autonomy as A, reliance as R, rollout
from .synth_reliance import generate_reviews


def pct(x):
    return f"{x * 100:.1f}%"


def main():
    rs = generate_reviews()
    n = len(rs)
    shown_acc = sum(R.relied(r) for r in rs) / n
    ign = sum(r.action == "ignored" for r in rs) / n
    print(f"复核记录 {n} 条，其中错误建议 {sum(not r.correct for r in rs)} 条，植入 {sum(r.planted for r in rs)} 条")
    print(f"建议被依赖的比例 {pct(shown_acc)}，未响应 {pct(ign)}")
    for name, sub in (("全部", rs), ("抽样", [r for r in rs if not r.planted]), ("植入", [r for r in rs if r.planted])):
        r, k, m, (lo, hi) = R.over_reliance(sub)
        print(f"过度依赖率（{name}） {pct(r)}（{k}/{m}），95%区间 {pct(lo)}～{pct(hi)}")
    r, k, m, (lo, hi) = R.under_reliance(rs)
    print(f"依赖不足率 {pct(r)}（{k}/{m}），95%区间 {pct(lo)}～{pct(hi)}")
    groups = R.by_user(rs)
    flagged = [u for u, v in groups.items() if R.rubber_stamp(v)["flag"]]
    print("橡皮图章信号", flagged)
    for tag, users in (("认真复核", [u for u in groups if u not in flagged]), ("信号用户", flagged)):
        sub = [r for u in users for r in groups[u]]
        o = R.over_reliance(sub)
        t = R.rubber_stamp(sub)
        print(f"{tag}：{len(users)}人，过度依赖率 {pct(o[0])}（{o[1]}/{o[2]}），被依赖建议的耗时中位数 错误{t['median_wrong_s']:.1f}秒 / 正确{t['median_right_s']:.1f}秒")

    st = {"一班": dict(users=10, adoption=0.80, correction=0.20), "二班": dict(users=10, adoption=0.70, correction=0.25),
          "三班": dict(users=9, adoption=0.75, correction=0.50), "夜班": dict(users=3, adoption=0.90, correction=0.10)}
    gates = {"adoption": (">=", 0.60), "correction": ("<=", 0.35)}
    rep = rollout.gate_report(st, gates)
    print("闸门", rep, "放行" if rollout.can_expand(rep) else "不放行")
    print(f"合并更正率 {pct(rollout.pooled(st, 'correction'))}（按用户数加权）")

    s = A.State(level=1)
    ok = dict(eval_margin=0.05, n_valid=200, correction_rate=0.2, over_upper=0.3, rollback_drill=True, review_capacity_ok=True)
    s.step("reversible", A.Evidence(**ok), approved_by_owner=True)
    s.step("reversible", A.Evidence(**{**ok, "drift_alarm": True}))
    for _ in range(3):
        s.step("reversible", A.Evidence(**ok), approved_by_owner=True)
    print("升降日志", s.log)


if __name__ == "__main__":
    main()
