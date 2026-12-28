"""生成合成内容与登记表。手册、经验线索和缺口记录均为虚构的合成数据。

用法：python -m hezhong_ops.docs.build [--data data]
历史复盘取data/history/reports_dev.jsonl，即第5章的开发样本；留出样本不在本目录。
"""
import argparse
import csv
import hashlib
import json
from datetime import date
from pathlib import Path

import yaml

from .gaps import deidentify
from .ingest import body_hash
from .reconcile import build_index

TODAY = date(2026, 12, 1)
OPS = "运维中心指定负责人"
APPROVERS = [OPS, "David", "Emma", "Alice"]
TOPICS = [("蓄电池电压低处置", "蓄电池电压低", "转人工门限", "V"), ("机房高温处置", "机房高温", "告警门限", "℃"),
          ("整流模块故障处置", "整流模块故障", "复位次数上限", "次"), ("市电中断处置", "市电中断", "续航告知门限", "min"),
          ("接地电阻超标处置", "接地电阻超标", "告警门限", "Ω"), ("风扇故障处置", "风扇故障", "告警门限", "rpm")]
VALUES = {"V1": [46.0, 35, 2, 60, 4.0, 1200], "V2": [45.0, 35, 2, 60, 4.0, 1200]}   # 刻意只在第一项不同
FIRMWARE = {"V1": ">=2.0,<3.5", "V2": ">=3.0,<4.0"}                                 # 两版范围有交叉
ELEMENT_CLASS = {"PWR": "电源设备", "BBU": "基站主设备", "TRS": "传输设备", "ENV": "动环设备"}


def entry(cid, title, ctype, body, path, system, owner, approver, scope, **kw):
    h = body_hash(body)
    base = {"id": cid, "version": "V1.0", "title": title, "content_type": ctype, "status": "有效",
            "risk": "一般", "evidence_status": "已核实",
            "verifications": [{"date": date(2026, 9, 15), "source": path, "conclusion": "核实通过"}],
            "source": {"system": system, "path": path, "sha256": hashlib.sha256(body.encode()).hexdigest(),
                       "body_sha256": h, "chain": ["原件", "解析结果", "审核记录"]},
            "owner": owner, "approver": approver, "reviewer": approver, "applies_to": scope,
            "effective_date": date(2026, 3, 1), "last_verified": date(2026, 9, 15), "valid_days": 180,
            "status_changed_at": date(2026, 9, 15),
            "access": {"level": "内部", "customer_related": False, "contains_pii": False},
            "supersedes": [], "conflicts_with": [], "params": []}
    base.update(kw)
    return base


def manuals(bodies):
    out, n = [], 0
    for ver in ("V1", "V2"):
        for i, (title, alarm, pname, unit) in enumerate(TOPICS):
            n += 1
            value = VALUES[ver][i]
            path = f"originals/manual_{ver.lower()}_{i + 1:02d}.txt"
            body = (f"【合成资料，非任何厂商手册】电源设备维护手册{ver}　{title}\n"
                    f"适用软件版本{FIRMWARE[ver]}。{pname}为{value}{unit}，达到门限后转人工处理。\n")
            bodies[path] = body
            out.append(entry(f"KB-DOC-{n:04d}", f"{title}（手册{ver}）", "程序与规程", body, path, "手册目录", OPS, OPS,
                             {"device_class": ["电源设备"], "model": ["型号A", "型号B"],
                              "firmware": FIRMWARE[ver], "region": "不限"},
                             version="V1.0" if ver == "V1" else "V2.1", risk="高",
                             params=[{"alarm": alarm, "name": pname, "value": value, "unit": unit}]))
    for e in (out[0], out[6]):                       # 第一项门限不同且范围交叉：已登记，待裁定
        e["status"], e["status_changed_at"] = "冲突待裁定", date(2026, 11, 20)
    out[0]["conflicts_with"], out[6]["conflicts_with"] = [out[6]["id"]], [out[0]["id"]]
    return out


def reports(data, bodies):
    out = []
    for n, line in enumerate(Path(data, "history/reports_dev.jsonl").read_text(encoding="utf-8").splitlines(), 1):
        x = json.loads(line)
        recs = x["inputs"]["records"]
        element = next((r["element"] for r in recs.values() if "element" in r), "")
        site = next((r["site"] for r in recs.values() if r.get("site", "").startswith("HZ-")), "")
        cls = ELEMENT_CLASS.get(element.split("-")[1] if element else "", "其他设备")
        cause = x["expected"].get("root_cause") or "起因未定"
        happened = "；".join(deidentify(r.get("text") or r.get("desc") or r.get("part_name", ""))
                            for k, r in sorted(recs.items()) if k in x["expected"].get("timeline", []))
        path = f"originals/report_{x['sample_id']}.txt"
        body = f"【合成数据】复盘{x['sample_id']}　起因：{cause}\n经过：{happened}\n"
        bodies[path] = body
        out.append(entry(f"KB-RPT-{n:04d}", f"复盘　{cause}（{x['sample_id']}）", "案例与复盘", body, path, "复盘报告目录",
                         OPS, OPS, {"device_class": [cls], "model": "不适用", "firmware": "不适用",
                                    "region": site[3:6] if site else "不限"},
                         version=f"评估集{x['added_in']}", valid_days=365))
    return out


def clues(bodies):
    rows = [  # 标题, 正文, 持有人, 证据状态, 状态, 风险
        ("值班核对次序", "先看备件预留记录，再看到库状态。", "Alice", "已核实", "有效", "一般"),
        ("老站续航不足　站点甲", "市电中断后该站较早退服，Bob本人处理过；观察时间未记录。", "Bob", "单一来源", "有效", "一般"),
        ("老站续航不足　站点乙", "转述自外场班组长，Bob未亲历。", "Bob", "单一来源", "有效", "一般"),
        ("老站续航不足　站点丙", "蓄电池已更换，原说法不再成立。", "Bob", "已推翻", "已退役", "一般"),
        ("整流模块复位技巧", "外场语音笔记转写：可先断开负载再复位。未经核实。", "外场班组", "单一来源", "草稿", "高")]
    out = []
    for n, (title, text, holder, evidence, status, risk) in enumerate(rows, 1):
        path = f"originals/clue_{n:02d}.txt"
        body = f"【合成数据】{title}\n观察与依据：{text}\n持有人：{holder}\n"
        bodies[path] = body
        ver = [{"date": date(2026, 10, 10), "source": "预留记录与到库记录比对", "conclusion": "核实通过"}] \
            if evidence == "已核实" else [{"date": date(2026, 10, 10), "source": "本人陈述",
                                        "conclusion": "已推翻" if evidence == "已推翻" else "待核"}]
        out.append(entry(f"KB-EXP-{n:04d}", title, "经验与判断", body, path, "线索登记", "Alice", "Alice",
                         {"device_class": ["电源设备"], "model": "不限", "firmware": "不适用", "region": "不限"},
                         status=status, risk=risk, evidence_status=evidence, verifications=ver,
                         effective_date=date(2026, 10, 1), last_verified=date(2026, 10, 10), valid_days=90,
                         status_changed_at=date(2026, 10, 10)))
    return out


def dump(path, obj):
    path.write_text(yaml.safe_dump(obj, allow_unicode=True, sort_keys=False), encoding="utf-8")


def build(data="data"):
    root, bodies = Path(data), {}
    (root / "registry").mkdir(parents=True, exist_ok=True)
    (root / "originals").mkdir(exist_ok=True)
    groups = {"manuals": manuals(bodies), "reports": reports(data, bodies), "clues": clues(bodies)}
    records = []
    for name, items in groups.items():
        dump(root / "registry" / f"{name}.yaml", items)
        records += items
    for path, body in bodies.items():
        (root / path).write_text(body, encoding="utf-8")
    dump(root / "config.yaml", {"approvers": APPROVERS})
    dump(root / "conflicts.yaml", [{
        "no": "CF-001", "key": f"{m}|蓄电池电压低|转人工门限", "ids": ["KB-DOC-0001", "KB-DOC-0007"],
        "difference": "46.0V与45.0V", "likely_cause": "待向厂商澄清", "judge": OPS, "result": None,
        "due": date(2026, 12, 18)} for m in ("型号A", "型号B")])
    dump(root / "events.yaml", [])
    dump(root / "verification_log.yaml", [                 # 合成的核实记录：10条到期，1条逾期
        {"id": f"KB-DOC-{i:04d}", "version": "V1.0" if i <= 6 else "V2.1", "due": date(2026, 9, 30),
         "done": date(2026, 10, 8) if i == 5 else date(2026, 9, 15), "source": "手册原件页面",
         "conclusion": "核实通过"} for i in range(2, 12)])
    dump(root / "tombstones.yaml", [])
    dump(root / "cache.yaml", [])
    dump(root / "eval_refs.yaml", [])
    dump(root / "vocabulary.yaml", {"蓄电池": ["蓄电池", "续航", "电压低"], "备件": ["备件", "预留", "到库"],
                                   "整流模块": ["整流"], "传输": ["传输", "光缆"], "高温": ["高温", "温度"]})
    dump(root / "source_list.yaml", [{"id": r["id"], "path": r["source"]["path"],
                                      "access_level": r["access"]["level"], "body": bodies[r["source"]["path"]]}
                                     for r in records])
    with open(root / "gaps.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["question", "time", "role", "result", "hit_id", "state", "asker", "impact"])
        w.writerows([
            ["蓄电池电压低到多少要转人工", "2026-11-23 09:10", "一线", "转人工", "KB-DOC-0001", "新增", "u1", "高"],
            ["电压低的门限是多少", "2026-11-24 14:02", "一线", "低置信", "KB-DOC-0007", "新增", "u2", "高"],
            ["传输光缆中断先找谁", "2026-11-25 08:40", "一线", "无答案", "", "新增", "u1", "中"],
            ["传输光缆中断先找谁", "2026-11-26 21:15", "一线", "无答案", "", "新增", "u1", "中"],
            ["光缆告警的排查步骤", "2026-11-27 10:00", "主管", "无答案", "", "新增", "u3", "中"],
            ["备件显示已到库为什么不能领", "2026-11-30 16:30", "一线", "被更正", "KB-EXP-0001", "新增", "u2", "中"]])
    (root / "index.json").write_text(json.dumps(build_index(records, TODAY), ensure_ascii=False, indent=1), encoding="utf-8")
    return records


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    print(f"已生成登记条目{len(build(args.data))}条，见{args.data}/")
