"""增量采集脚本（脚本六）：按标识与正文哈希判断新增、变更和重复（12.2.2）。

标识由登记表分配，不由路径推出。来源清单为YAML：id（可缺）、path、access_level、body。
用法：python -m hezhong_ops.docs.ingest [--data data]
"""
import argparse
import hashlib
import re


def body_hash(text):
    return hashlib.sha256(re.sub(r"\s+", "", text).encode("utf-8")).hexdigest()


def collect(records, source_items):
    """返回{new, changed, unchanged, duplicate, sync, missing}。"""
    latest = {}
    for r in records:
        latest[r["id"]] = r
    by_hash = {r["source"]["body_sha256"]: r["id"] for r in records}
    out = {k: [] for k in ("new", "changed", "unchanged", "duplicate", "sync", "missing")}
    present = set()
    for item in source_items:
        h, cid = body_hash(item["body"]), item.get("id")
        rec = latest.get(cid)
        if rec is None:
            if h in by_hash:                      # 路径变化导致标识丢失的同一内容
                out["duplicate"].append({"path": item["path"], "same_as": by_hash[h]})
                present.add(by_hash[h])
            else:
                out["new"].append(item["path"])
            continue
        present.add(cid)
        out["unchanged" if rec["source"]["body_sha256"] == h else "changed"].append(cid)
        # 正文未变时可跳过正文处理，但权限与来源位置仍须同步
        if rec["access"]["level"] != item.get("access_level", rec["access"]["level"]):
            out["sync"].append({"id": cid, "field": "access.level", "to": item["access_level"]})
        if rec["source"]["path"] != item["path"]:
            out["sync"].append({"id": cid, "field": "source.path", "to": item["path"]})
    out["missing"] = sorted(set(latest) - present)     # 来源中已消失：标记待撤回，不直接删除
    return out


def main():
    from .registry import load, load_yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    for k, v in collect(load(args.data), load_yaml(args.data, "source_list.yaml", [])).items():
        print(f"{k}：{len(v)}　{v if k != 'unchanged' else ''}")


if __name__ == "__main__":
    main()
