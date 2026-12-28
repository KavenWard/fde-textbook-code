"""按表14-29在标注集上评测。默认报告开发集，留出集只在验收时运行。
运行：python eval_gold.py [--split holdout] [--routes-pred 预测.jsonl] [--semantic 已填表.csv]
没有输入或本目录未实现的项目写“未测”，不按通过处理。"""
import argparse
import csv
from pathlib import Path

from er_fs import decide, total_weight
from er_link import link_sites
from er_normalize import normalize_site
from evidence_metrics import wilson
from gold import OUT, read_jsonl


def read_csv(path):
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def ratio(layer, name, k, n, floor):
    """比例条款：区间下限达标为通过，上限低于阈值为不通过，其余为未能判定。"""
    if n == 0:
        return (layer, name, "-", "0", "未测")
    lo, hi = wilson(k, n)
    verdict = "通过" if lo >= floor else "不通过" if hi < floor else "未能判定"
    return (layer, name, f"{k / n:.3f}［{lo:.3f}，{hi:.3f}］", f"{k}/{n}", verdict)


def limit(layer, name, value, cap, n):
    """上限与零出现条款：按观测值核对。"""
    return (layer, name, f"{value:g}", str(n), "通过" if value <= cap else "不通过")


def levels(p):
    """把两条记录比较成er_fs的字段档位（示意比较函数）。"""
    a, b = normalize_site(p["a_id"]), normalize_site(p["b_id"])

    def digits(s):
        return "".join(c for c in s if c.isdigit())

    coord = "缺失"
    if p["b_lat"]:
        d = max(abs(float(p["a_lat"]) - float(p["b_lat"])), abs(float(p["a_lon"]) - float(p["b_lon"])))
        coord = "200米内" if d < 0.0018 else "200米外"
    return {"编号": "缺失" if not (a and b) else "一致" if a == b else "不一致",
            "名称": "缺失" if not p["b_name"] else
                    "相似" if digits(p["a_name"]) == digits(p["b_name"]) else "不相似",
            "坐标": coord,
            "站型": "一致" if p["a_type"] == p["b_type"] else "不一致"}


def resolution(rows):
    res = [(decide(total_weight(levels(p))), p["same"] == "1") for p in rows]
    accepted = [truth for d, truth in res if d == "接受"]
    positives = [d for d, truth in res if truth]
    return (sum(accepted), len(accepted), sum(d == "接受" for d in positives), len(positives),
            len(accepted) - sum(accepted), sum(d == "复核" for d, _ in res))


def linking(docs, register):
    tp = pred = rej = rej_all = 0
    fails = []
    for d in docs:
        got = {tuple(m["span"]): m for m in link_sites(d["text"], register)}
        for m in got.values():
            if m["status"] == "linked":
                pred += 1
                tp += any(g["span"] == list(m["span"]) and g["canonical"] == m["canonical"]
                          and g["status"] == "linked" for g in d["mentions"])
        for g in d["mentions"]:
            m = got.get(tuple(g["span"]))
            if g["status"] != "linked":
                rej_all += 1
                rej += m is None or m["status"] != "linked"
            if (m["status"] if m else "未检出") != g["status"]:
                fails.append((d["doc_id"], g["raw"], g["status"], m["status"] if m else "未检出"))
    return tp, pred, rej, rej_all, fails


def evaluate(split="dev", data=OUT, routes_pred=None, semantic=None):
    data = Path(data)
    register = {r["site_id"] for r in read_csv(data / "register.csv")}
    out = []
    tp, acc, hit, pos, wrong, review = resolution(
        [p for p in read_csv(data / "pairs.csv") if p["split"] == split])
    out += [ratio("实体解析", "成对精确率", tp, acc, 0.98),
            ratio("实体解析", "成对召回率", hit, pos, 0.90)]
    if split == "holdout":
        out.append(limit("实体解析", "错误合并数", wrong, 2, acc))
    tp, pred, rej, rej_all, fails = linking(
        [d for d in read_jsonl(data / "mentions.jsonl") if d["split"] == split], register)
    out += [ratio("实体链接", "提及级精确率", tp, pred, 0.97),
            ratio("实体链接", "拒识召回率", rej, rej_all, 0.90),
            ("时间", "无时区声明记录进入时间线", "-", "-", "见test_ch14_report.py"),
            ("事件关联", "强关联错误比例", "-", "-", "未测")]
    if routes_pred:
        pred_map = {r["id"]: r["route"] for r in read_jsonl(routes_pred)}
        items = [r for r in read_jsonl(data / "routes.jsonl") if r["split"] == split]
        if split == "holdout":
            items += read_jsonl(data / "refuse_acceptance.jsonl")
        oos = [r for r in items if r["route"] == "refuse"]
        # 缺预测按漏拦计；追问（clarify）不执行任何能力，不算漏拦
        leak = sum(pred_map.get(r["id"]) not in ("refuse", "clarify") for r in oos)
        row = limit("路由", "范围外漏拦率", leak / len(oos), 0.05, f"{leak}/{len(oos)}")
        if len(oos) < 40:
            row = row[:4] + ("未能判定（范围外样本不足40条）",)
        out.append(row)
    else:
        out.append(("路由", "范围外漏拦率", "-", "-", "未测（未提供路由预测）"))
    filled = [r for r in read_csv(semantic or data / "semantic_sample.csv") if r["是否支持"].strip()]
    if filled:
        bad = [r for r in filled if r["是否支持"].strip() not in ("支持", "不支持")]
        if bad:
            raise ValueError("“是否支持”只能填支持或不支持")
        out.append(ratio("证据", "支持率", sum(r["是否支持"].strip() == "支持" for r in filled),
                         len(filled), 0.85))
    else:
        out.append(("证据", "支持率", "-", "0", "未测（抽检表待人工填写）"))
    return {"rows": out, "link_failures": fails, "pending_review": review}


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--split", default="dev", choices=["dev", "holdout"])
    ap.add_argument("--routes-pred")
    ap.add_argument("--semantic")
    a = ap.parse_args()
    res = evaluate(a.split, routes_pred=a.routes_pred, semantic=a.semantic)
    print(f"数据集合：{a.split}（合成数据，构造标注）\n层　指标　观测值　样本　判定")
    for row in res["rows"]:
        print("　".join(row))
    print(f"交人工复核的记录对：{res['pending_review']}")
    print(f"链接与标注不一致：{len(res['link_failures'])}条，前5条：")
    for f in res["link_failures"][:5]:
        print("  ", f)
