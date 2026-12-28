"""传播对账脚本（脚本四）：登记表与索引、缓存、评估样本、墓碑比对（12.4.5）。

索引用只含内容标识、版本和状态的JSON代替。
用法：python -m hezhong_ops.docs.reconcile [--data data] [--today 2026-12-01] [--build]
"""
import argparse
import json
from datetime import date, timedelta
from pathlib import Path

from .model import SEARCHABLE, check_searchable
from .scan import expired

SYNC_DAYS = 1          # 约定同步时限（示意），实际数值由David认定


def index_policy(rec, today):
    """按状态、风险和到期规则决定条目在索引中的样子；不可检索返回None。"""
    if rec["status"] not in SEARCHABLE or check_searchable(rec):
        return None
    notice = []
    if rec["status"] == "冲突待裁定":
        notice.append("存在冲突")
    if rec["status"] == "已被取代":
        notice.append("已有新版，仅限适用范围匹配的存量对象")
    if rec["evidence_status"] == "单一来源":
        if rec["risk"] == "高":
            return None                      # 可能导致操作后果：核实后才允许检索
        notice.append("单一来源、待核")
    rank = "正常"
    if rec["status"] == "待核实" or expired(rec, today):
        if rec["content_type"] in ("事实与参数", "程序与规程") and rec["risk"] == "高":
            return None                      # 高风险内容到期下架
        if rec["content_type"] == "案例与复盘":
            rank = "降权"
        notice.append("超过有效期、待核实")
    return {"id": rec["id"], "version": rec["version"], "status": rec["status"],
            "notice": notice, "rank": rank}


def build_index(records, today, tombstones=()):
    dead = {t["id"] for t in tombstones}
    return [p for r in records if r["id"] not in dead and (p := index_policy(r, today))]


def reconcile(records, index, today, tombstones=(), cache=(), eval_refs=()):
    """返回差异列表；level为“立即处理”的表示不该可见的内容仍可见。"""
    diffs = []
    dead = {t["id"] for t in tombstones}
    should = {(r["id"], r["version"]): index_policy(r, today) for r in records if r["id"] not in dead}
    have = {(i["id"], i["version"]): i for i in index}
    for r in records:
        key = (r["id"], r["version"])
        want = should.get(key)
        if want and key not in have and today - r["status_changed_at"] > timedelta(days=SYNC_DAYS):
            diffs.append({"id": key[0], "kind": "漏建索引", "level": "修复"})
        elif want and key in have and have[key] != want:
            diffs.append({"id": key[0], "kind": "索引中的状态或提示过时", "level": "修复"})
    for key in have:
        if not should.get(key):
            diffs.append({"id": key[0], "kind": "不应检索的内容仍在索引", "level": "立即处理"})
    gone = dead | {r["id"] for r in records if r["status"] == "已撤回"}
    for place, refs in (("缓存", cache), ("评估样本", eval_refs)):
        for ref in refs:
            if ref["content_id"] in gone:
                diffs.append({"id": ref["content_id"], "kind": f"{place}仍引用已撤回内容", "level": "立即处理"})
    return diffs


def main():
    from .registry import load, load_yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--today", default="2026-12-01", type=date.fromisoformat)
    ap.add_argument("--build", action="store_true", help="按登记表重建索引")
    args = ap.parse_args()
    records = load(args.data)
    tomb = load_yaml(args.data, "tombstones.yaml", [])
    path = Path(args.data, "index.json")
    if args.build:
        path.write_text(json.dumps(build_index(records, args.today, tomb), ensure_ascii=False, indent=1), encoding="utf-8")
    index = json.loads(path.read_text(encoding="utf-8"))
    diffs = reconcile(records, index, args.today, tomb,
                      load_yaml(args.data, "cache.yaml", []), load_yaml(args.data, "eval_refs.yaml", []))
    print(f"索引条目{len(index)}条，差异{len(diffs)}项")
    for d in diffs:
        print(f"{d['level']}　{d['id']}　{d['kind']}")


if __name__ == "__main__":
    main()
