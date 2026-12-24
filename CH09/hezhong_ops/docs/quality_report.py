"""质量报告：运行 quality_checks 中的全部检查，对照阈值给出结论，按来源、按字段列出，不合成总分。"""
from pathlib import Path

import yaml

from . import quality_checks as qc

THRESHOLDS = Path(__file__).resolve().parent / "thresholds.yaml"
SCRIPT_VERSION = "0.2"


def build(export_dir, thresholds_path=THRESHOLDS):
    with open(thresholds_path, encoding="utf-8") as f:
        th = yaml.safe_load(f)
    _, _, results = qc.run_all(export_dir)
    rows = []
    for r in results:
        t = th["checks"][r.cid]
        pct = 100 * r.failed / r.population if r.population else 0.0
        rows.append({"编号": r.cid, "来源": r.source, "字段": r.field, "维度": r.dimension, "检查项": r.rule,
                     "参加检查": r.population, "不满足": r.failed, "不满足比例": pct,
                     "阈值": t["max_fail_pct"], "结论": "达标" if pct <= t["max_fail_pct"] else "未达标",
                     "阈值理由": t["reason"]})
    meta = {"检查脚本版本": SCRIPT_VERSION, "阈值文件版本": th["version"], "阈值状态": th["status"]}
    return rows, meta


def to_markdown(rows, meta):
    head = [f"检查脚本版本 {meta['检查脚本版本']}；阈值文件版本 {meta['阈值文件版本']}（{meta['阈值状态']}）", "",
            "| 编号 | 来源·字段 | 检查项 | 参加检查 | 不满足 | 比例% | 阈值% | 结论 |", "|---|---|---|---|---|---|---|---|"]
    for r in rows:
        head.append(f"| {r['编号']} | {r['来源']}·{r['字段']} | {r['检查项']} | {r['参加检查']:,} | {r['不满足']:,} | "
                    f"{r['不满足比例']:.1f} | {r['阈值']} | {r['结论']} |")
    return "\n".join(head)


if __name__ == "__main__":
    import sys
    rows, meta = build(sys.argv[1] if len(sys.argv) > 1 else "data/synth_export")
    print(to_markdown(rows, meta))
    print("达标", sum(r["结论"] == "达标" for r in rows), "未达标", sum(r["结论"] == "未达标" for r in rows))
