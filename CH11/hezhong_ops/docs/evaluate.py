"""按载体分别评估并对照表11-11；三种方法做配对计数。结果只对合成数据成立。

用法：python -m hezhong_ops.docs.evaluate --data data [--split dev|holdout]
"""
import argparse
import json
from collections import defaultdict
from datetime import datetime
from pathlib import Path

from . import extract, parse, pipeline
from .model import StandInModel
from .validate import grounded, load_ledger

METHODS = ("rules", "model", "hybrid")


def gold_fields(entry):
    g = entry["gold"]
    if entry["doc_type"] == "contract":
        out = {k: g[k] for k in ("contract_no", "effective_date", "end_date")}
        out.update({f"tiers.{k}": v for k, v in g["tiers"].items()})
    elif entry["doc_type"] == "inspection":
        out = {"site_ref": g["site_ref"], "inspected_on": g["inspected_on"]}
        out.update({f"items.{k}": v for k, v in g["items"].items()})
    else:
        out = dict(g)
    return out


def same(value, gold):
    if hasattr(value, "isoformat"):
        value = value.isoformat()
    return value == gold


def wrong_fields(entry, result):
    got = extract.flat(result.obj)
    return [k for k, v in gold_fields(entry).items()
            if k not in got or got[k].status != "present" or not same(got[k].value, v)]


def gold_cells(entry):
    g = entry["gold"]
    if entry["doc_type"] == "contract":
        cells = ["故障等级", "响应时限", "备注", "重大", f"{g['tiers']['重大']}分钟", "自通知时起算"]
        if not g["normal_in_body_only"]:
            cells += ["一般", f"{g['tiers']['一般']}分钟"]
    elif entry["doc_type"] == "inspection":
        cells = ["检查项", "读数"]
        for k, v in g["items"].items():
            cells += [k, str(v)]
    else:
        return []
    return cells


def cell_counts(entry, result):
    if result.doc is None:
        return 0, len(gold_cells(entry))
    got = [c.text.replace(" ", "") for cells in result.doc.tables().values() for c in cells]
    hit = 0
    for want in gold_cells(entry):
        if want in got:
            got.remove(want)
            hit += 1
    return hit, len(gold_cells(entry))


def ratio(a, b):
    return f"{a}/{b}" + (f"（{a / b:.1%}）" if b else "")


def evaluate(data_dir, split):
    root = Path(data_dir)
    ledger = load_ledger(root / "ledger.csv")
    entries = [e for e in json.loads((root / "manifest.json").read_text(encoding="utf-8"))
               if e["split"] == split and e["doc_type"] != "checklist"]
    model = StandInModel()
    by_method, c = {}, defaultdict(lambda: [0, 0])
    for method in METHODS:
        by_method[method] = {}
        for e in entries:
            data = (root / "files" / e["file"]).read_bytes()
            by_method[method][e["file"]] = pipeline.run(e["file"], data, ledger, method, model)
    main = by_method["hybrid"]
    unfounded_published = low_published = 0
    for e in entries:
        r, car = main[e["file"]], e["carrier"]
        data = (root / "files" / e["file"]).read_bytes()
        kind = parse.intake.check(e["file"], data)[0]
        expect = {"text_pdf": "pdf", "scan_pdf": "pdf", "photo": "jpeg"}.get(car, car)
        c["类型判定"][0] += kind == expect
        c["类型判定"][1] += 1
        if e["quality"] >= 2:
            direct = r.doc is not None and "ocr" in r.doc.path_used.values() \
                and not any(f.startswith("enhanced") for f in r.doc.flags)
            c["低质量页直通"][0] += direct
            c["低质量页直通"][1] += 1
        hit, total = cell_counts(e, r)
        c[f"表格单元格|{car}"][0] += hit
        c[f"表格单元格|{car}"][1] += total
        if r.doc is not None and "ocr" in r.doc.path_used.values():
            grade = "增强档" if any(f.startswith("enhanced") for f in r.doc.flags) else "直通档"
            text = "".join(x.text for x in r.doc.elements).replace(" ", "")
            for name, v in gold_fields(e).items():
                if name in ("effective_date", "end_date", "inspected_on"):
                    continue
                token = str(v)
                if any(ch.isdigit() for ch in token):
                    c[f"数字串|{grade}"][0] += token in text
                    c[f"数字串|{grade}"][1] += 1
        c[f"整份全对|{car}"][0] += r.outcome not in ("returned", "failed") and not wrong_fields(e, r)
        c[f"整份全对|{car}"][1] += 1
        if r.outcome == "publish":
            unfounded_published += sum(not grounded(r.doc, f) for f in extract.flat(r.obj).values())
            low_published += e["quality"] >= 3
        c["转人工"][0] += r.outcome == "review"
        c["转人工"][1] += 1
        c["退回或失败"][0] += r.outcome in ("returned", "failed")
        c["退回或失败"][1] += 1
    docs_ok = {m: {f for f, r in by_method[m].items() if r.doc_type == "contract"
                   and not wrong_fields(next(e for e in entries if e["file"] == f), r)} for m in METHODS}
    paired = {f"{a}对{b}": [len(docs_ok[a] - docs_ok[b]), len(docs_ok[b] - docs_ok[a])]
              for a, b in (("hybrid", "rules"), ("hybrid", "model"), ("model", "rules"))}
    leaks = sum(bool(extract.PHONE.search(p)) for p in model.seen)
    return {
        "split": split, "documents": len(entries), "model": model.name,
        "counts": {k: ratio(*v) for k, v in sorted(c.items())},
        "零出现项": {"依据核对不通过却被发布的字段数": unfounded_published,
                    "送出内容中的电话号码次数": leaks, "已发布层中质量不足的页": low_published},
        "复核_植入错误发现率": "未执行（需要人工复核者）",
        "云端与本地模型对比": "未执行（未调用任何模型）",
        "配对计数_仅前者对_仅后者对": paired,
        "review_queue_size": len(pipeline.review_queue(main.values())),
    }


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--split", default="dev", choices=["dev", "holdout"])
    args = ap.parse_args()
    reg = Path(args.data) / "holdout_register.json"
    if args.split == "holdout" and reg.exists():
        raise SystemExit(f"留出集已运行并登记：{reg}。按约定不重复运行。")
    report = evaluate(args.data, args.split)
    Path("out").mkdir(exist_ok=True)
    Path(f"out/report_{args.split}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.split == "holdout":
        reg.write_text(json.dumps({"run_at": datetime.now().isoformat(timespec="seconds"),
                                   "report": "out/report_holdout.json"}), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
