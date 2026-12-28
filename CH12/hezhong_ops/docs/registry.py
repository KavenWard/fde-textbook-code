"""登记表读写与模式和校验脚本（脚本一）：九条校验规则。

用法：python -m hezhong_ops.docs.registry [--data data] [--previous 旧登记目录]
"""
import argparse
import sys
from pathlib import Path

import yaml
from pydantic import ValidationError

from .conflicts import unregistered
from .model import SEARCHABLE, Entry, check_searchable, check_transition


def load(data_dir):
    """返回原始字典列表；每类内容一个YAML文件。"""
    out = []
    for f in sorted(Path(data_dir, "registry").glob("*.yaml")):
        out += yaml.safe_load(f.read_text(encoding="utf-8")) or []
    return out


def load_yaml(data_dir, name, default):
    p = Path(data_dir, name)
    return yaml.safe_load(p.read_text(encoding="utf-8")) if p.exists() else default


def _unknown(scope):
    return any(scope.get(k) in (None, "", "未知", [], ["未知"])
               for k in ("device_class", "model", "firmware", "region"))


def cycles(records):
    graph = {(r["id"], r["version"]): [(s["id"], s["version"]) for s in r.get("supersedes", [])] for r in records}
    seen, path, bad = set(), [], set()

    def walk(node):
        if node in path:
            bad.update(path[path.index(node):])
            return
        if node in seen:
            return
        path.append(node)
        for nxt in graph.get(node, []):
            walk(nxt)
        path.pop()
        seen.add(node)

    for n in graph:
        walk(n)
    return bad


def validate(records, approvers, previous=(), conflicts=()):
    """校验一次提交。返回(处理后的记录, 错误列表, 降级列表)；有错误即拒绝提交。"""
    old = {(r["id"], r["version"]): r for r in previous}
    errors, downgraded, out, seen = [], [], [], set()
    for raw in records:
        rec = dict(raw)
        key = (rec.get("id"), rec.get("version"))
        tag = f"{key[0]}@{key[1]}"
        is_new = key not in old
        # 新提交且适用范围未知：降为草稿（唯一不拒绝的违规）
        if is_new and rec.get("status") != "草稿" and _unknown(rec.get("applies_to") or {}):
            downgraded.append(f"{tag}：适用范围未知，由{rec.get('status')}降为草稿")
            rec["status"] = "草稿"
        out.append(rec)
        try:
            Entry.model_validate(rec)                       # 规则1、3、7、8的取值部分
        except ValidationError as e:
            for err in e.errors():
                errors.append(f"{tag}：{'.'.join(map(str, err['loc']))} {err['msg']}")
        if key in seen:                                     # 规则2
            errors.append(f"{tag}：标识与版本号重复")
        seen.add(key)
        if not is_new and old[key]["status"] != rec.get("status"):      # 规则4
            errors += [f"{tag}：{m}" for m in
                       check_transition(old[key]["status"], rec.get("status"), rec.get("approver"), approvers)]
        if rec.get("status") in SEARCHABLE:
            errors += [f"{tag}：{m}" for m in check_searchable(rec)]     # 规则9
            if not rec.get("reviewer"):
                errors.append(f"{tag}：无审核人不得生效")
            if rec.get("approver") not in approvers:
                errors.append(f"{tag}：批准人无权限")
        passed = [v for v in rec.get("verifications", []) if v.get("conclusion") == "核实通过"]
        if rec.get("evidence_status") == "已核实" and not passed:        # 规则8
            errors.append(f"{tag}：没有核实通过的记录，应标为单一来源并注明待核")
        if str(rec.get("last_verified", "")) < str(rec.get("effective_date", "")):
            errors.append(f"{tag}：最后核实日期早于生效日期")
    for node in sorted(cycles(out)):                        # 规则5
        errors.append(f"{node[0]}@{node[1]}：取代关系成环")
    for c in unregistered(out, conflicts):
        for i in c["ids"]:
            if any(r["id"] == i and r["status"] == "有效" for r in out):
                errors.append(f"{i}：与其他条目的门限冲突尚未登记，不得标为有效（{c['key']}）")
    return out, errors, downgraded


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--previous")
    args = ap.parse_args()
    cfg = load_yaml(args.data, "config.yaml", {})
    prev = load(args.previous) if args.previous else []
    records, errors, downgraded = validate(load(args.data), cfg["approvers"], prev,
                                           load_yaml(args.data, "conflicts.yaml", []))
    print(f"登记条目{len(records)}条")
    for line in downgraded + errors:
        print(line)
    print("拒绝提交" if errors else "校验通过")
    sys.exit(1 if errors else 0)


if __name__ == "__main__":
    main()
