"""14.9.1第三部分的标注集。由脚本按固定种子生成，标准答案在造数据时确定。
这是“构造出来的标准答案”，不是人工独立标注，只能用来练习评测流程和检查脚本。
运行：python gold.py　生成data/gold/。全部内容为虚构。"""
import csv
import json
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC, OUT = HERE / "gold_src", HERE / "data" / "gold"
SEED = 20261110


def read_jsonl(path):
    return [json.loads(x) for x in Path(path).read_text(encoding="utf-8").splitlines() if x]


def write_jsonl(path, rows):
    Path(path).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows),
                          encoding="utf-8", newline="\n")


def write_csv(path, head, rows):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(head)
        w.writerows(rows)


def reports():
    """30份复盘报告的要素：在第5章的标注上补站点、起止时间、备件和处理过程。"""
    out = []
    for s in read_jsonl(SRC / "ch05_reports.jsonl"):
        rec, tl = s["inputs"]["records"], s["expected"]["timeline"]
        site = next(rec[i]["site"] for i in tl if "site" in rec[i])
        out.append({
            "report_id": s["sample_id"], "split": s["split"], "site": site,
            "start": rec[tl[0]]["ts"], "end": rec[tl[-1]]["ts"],
            "parts": [{"part": v["part_name"], "state": v["state"]}
                      for v in rec.values() if v["type"] == "ticket_part"],
            "process": [rec[i]["text"] for i in tl if rec[i]["type"] == "worklog"],
            "root_cause": s["expected"]["root_cause"],
            "timeline": tl, "evidence": s["expected"]["evidence"],
            "records": rec})
    return out


def mentions(reps, rnd):
    """提及标注。每条文本一到两处提及，含短写法、型号混淆、未收录编号和改写写法。"""
    out = []

    def add(split, parts):
        text, marks = "", []
        for p in parts:
            if isinstance(p, str):
                text += p
                continue
            raw, key, status = p
            marks.append({"raw": raw, "span": [len(text), len(text) + len(raw)],
                          "canonical": key, "status": status})
            text += raw
        out.append({"doc_id": f"M{len(out) + 1:03d}", "split": split, "text": text,
                    "mentions": marks})

    for r in reps:
        key, num = r["site"], int(r["site"][-4:])
        forms = [key, f"E{num}", f"东区{num}站"]
        add(r["split"], [(rnd.choice(forms), key, "linked"), f"于{r['start']}出现告警，随后到站处理。"])
        kind = len(out) % 5
        if kind == 0:
            add(r["split"], ["更换的设备型号为", (f"E{num}", None, "not_site"), "，与原型号一致。"])
        elif kind == 1:
            add(r["split"], ["记录中提到", (f"E{num}", None, "ambiguous"), "，上下文没有其他信息。"])
        elif kind == 2:
            bad = f"HZ-S-E-{9000 + num % 900:04d}"
            add(r["split"], ["转派单写的站点是", (bad, None, "not_in_register"), "，台账中查不到。"])
        elif kind == 3:
            add(r["split"], ["抄录时写成了站点", (f"e{num}", key, "linked"), "，实为同一机房。"])
        else:
            add(r["split"], ["巡检发现", (f"E{num}", key, "linked"), "机房空调停机。"])
    return out


def pairs(reps, rnd):
    """对应关系的标准答案：两条来源记录是否为同一站点。含坐标相近、名称相似的难负例。"""
    base = []
    for i, key in enumerate(sorted({r["site"] for r in reps})):
        lat, lon = 30 + i * 0.01, 120 + i * 0.013          # 虚构坐标
        base.append((key, f"东区{int(key[-4:])}站", lat, lon, rnd.choice(["宏站", "室分"])))
    rows = []

    def noisy(site):
        key, name, lat, lon, typ = site
        num = int(key[-4:])
        sid = rnd.choice([key, key, f"E{num}", ""])
        nm = rnd.choice([name, name, f"E{num}机房", f"{num}号基站", ""])
        miss = rnd.random() < 0.1
        jit = rnd.choice([0.0002, 0.0005, 0.0008, 0.005])   # 末档超过200米
        t = typ if rnd.random() > 0.03 else ("室分" if typ == "宏站" else "宏站")
        return [sid, nm, "" if miss else round(lat + jit, 6), "" if miss else round(lon, 6), t]

    for i, s in enumerate(base):
        split = "holdout" if i % 3 == 0 else "dev"
        a = [s[0], s[1], round(s[2], 6), round(s[3], 6), s[4]]
        near = (f"HZ-S-E-{int(s[0][-4:]) + 1:04d}", f"东区{int(s[0][-4:]) + 1}站",
                s[2] + 0.0009, s[3], s[4])
        far = base[(i + 7) % len(base)]
        for b, same in [(noisy(s), 1), (noisy(s), 1), (noisy(near), 0), (noisy(far), 0)]:
            rows.append([f"P{len(rows) + 1:03d}", split, *a, *b, same])
    return [s[0] for s in base], rows


def semantic(reps):
    """语义抽检表：只列断言和证据原文，“是否支持”由人填写。取开发集。"""
    rows = []
    for r in [x for x in reps if x["split"] == "dev"]:
        rec = r["records"]
        items = [(f"{r['site']}本次故障的根因是{r['root_cause']}。", r["evidence"]),
                 (f"本次处理过程从{r['start']}持续到{r['end']}。",
                  [r["timeline"][0], r["timeline"][-1]])]
        for claim, ids in items:
            ev = "；".join(f"{i}：{json.dumps(rec[i], ensure_ascii=False)}" for i in ids)
            rows.append([f"S{len(rows) + 1:03d}", r["report_id"], claim, ev, "", ""])
    return rows


def build(out=OUT):
    rnd = random.Random(SEED)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    reps = reports()
    write_jsonl(out / "reports.jsonl", reps)
    write_jsonl(out / "mentions.jsonl", mentions(reps, rnd))
    register, rows = pairs(reps, rnd)
    write_csv(out / "register.csv", ["site_id"], [[x] for x in register])
    side = ["id", "name", "lat", "lon", "type"]
    write_csv(out / "pairs.csv", ["pair_id", "split"] + [f"a_{x}" for x in side]
              + [f"b_{x}" for x in side] + ["same"], rows)
    write_csv(out / "timeline_order.csv", ["report_id", "split", "order", "record_id"],
              [[r["report_id"], r["split"], n, i] for r in reps
               for n, i in enumerate(r["timeline"], 1)])
    for name in ("routes", "refuse_acceptance"):
        write_jsonl(out / f"{name}.jsonl", read_jsonl(SRC / f"{name}.jsonl"))
    write_csv(out / "semantic_sample.csv",
              ["sample_id", "report_id", "claim", "evidence", "是否支持", "标注人"], semantic(reps))


if __name__ == "__main__":
    build()
    print(f"已写入{OUT}")
