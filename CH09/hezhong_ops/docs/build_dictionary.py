"""数据字典生成：技术元数据来自契约，业务元数据来自 dictionary_status.yaml，敏感级别来自 sensitivity.yaml。

确认状态：待确认、已确认、待复核（确认之后契约中的定义又变了）、未申请（敏感字段，不导入）。
"""
import csv
import hashlib
import json
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
CONTRACT = ROOT / "ingest" / "contracts" / "trouble_tickets_export.yaml"
STATUS = Path(__file__).resolve().parent / "dictionary_status.yaml"
SENS = ROOT / "semantic" / "sensitivity.yaml"
TYPE_CN = {"string": "字符串", "timestamp": "时间"}
COLUMNS = ["表", "字段", "含义", "类型与取值", "敏感级别", "负责角色", "契约版本", "确认状态"]


def _load(p):
    with open(p, encoding="utf-8") as f:
        return yaml.safe_load(f)


def definition_digest(field):
    return hashlib.sha256(json.dumps(field, ensure_ascii=False, sort_keys=True).encode("utf-8")).hexdigest()[:12]


def type_desc(f):
    parts = [TYPE_CN.get(f["type"], f["type"])]
    if f.get("key"):
        parts.append("主键")
    if f.get("required"):
        parts.append("必填")
    if "required_when" in f:
        parts.append("条件必填")
    if "pattern" in f:
        parts.append("有写法约束")
    if "allowed" in f:
        parts.append("取值" + "、".join(f["allowed"]) + ("（旧值" + "、".join(f["legacy"]) + "）" if f.get("legacy") else ""))
    return "；".join(parts)


def build(contract_path=CONTRACT, status_path=STATUS, sens_path=SENS):
    ct, st, sens = _load(contract_path), _load(status_path), _load(sens_path)
    table = ct["source"]["table"]
    levels = {(r["table"], r["column"]): r for r in sens["fields"]}
    entries, seen = [], set()
    for f in ct["fields"]:
        key = f"{table}.{f['name']}"
        seen.add(key)
        meta = st["fields"].get(key, {})
        state = meta.get("state", "待确认")
        if state == "已确认" and meta.get("confirmed_digest") != definition_digest(f):
            state = "待复核"
        entries.append({"表": table, "字段": f["name"], "含义": f.get("meaning", ""),
                        "类型与取值": type_desc(f), "敏感级别": levels.get((table, f["name"]), {}).get("level", "内部"),
                        "负责角色": meta.get("owner", "未指定"), "契约版本": ct["version"], "确认状态": state,
                        "备注": meta.get("note", "")})
    for (t, c), r in levels.items():
        if not r.get("read_in_project", True):
            entries.append({"表": t, "字段": c, "含义": r["label"], "类型与取值": "—", "敏感级别": r["level"],
                            "负责角色": "—", "契约版本": "—", "确认状态": "未申请", "备注": "不导入"})
    stale = sorted(k for k in st["fields"] if k not in seen)
    return entries, stale


def unconfirmed_in_layer(layer_path, entries):
    """语义层中被引用的维度字段，凡字典里不是“已确认”的，逐项列出。"""
    layer = _load(layer_path)
    state = {(e["表"], e["字段"]): e["确认状态"] for e in entries}
    out = []
    for ent in layer["entities"]:
        for d in ent.get("dimensions", []):
            s = state.get((ent["table"], d["column"]))
            if s is not None and s != "已确认":
                out.append((ent["table"], d["column"], s))
    return out


def to_csv(entries, path):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS + ["备注"])
        w.writeheader()
        w.writerows(entries)


if __name__ == "__main__":
    es, stale = build()
    for e in es:
        print(" | ".join(str(e[c]) for c in COLUMNS))
    print("契约中已不存在的条目：", stale)
    print("语义层引用而未确认的字段：", unconfirmed_in_layer(ROOT / "semantic" / "semantic_layer.yaml", es))
