"""扫描脚本（脚本二）：到期与触发事件、重复内容。

用法：python -m hezhong_ops.docs.scan [--data data] [--today 2026-12-01]
"""
import argparse
from datetime import date, timedelta


def expired(rec, today):
    return rec["last_verified"] + timedelta(days=rec["valid_days"]) < today


def hit_by_event(rec, event):
    scope = rec["applies_to"]
    cls = scope["device_class"] if isinstance(scope["device_class"], list) else [scope["device_class"]]
    return event["device_class"] in cls and rec["last_verified"] < event["date"]


def scan(records, today, events=()):
    """返回(更新后的记录, 通知列表)。冲突待裁定的保留原状态，另记到期事项。"""
    out, notices = [], []
    for rec in records:
        rec = dict(rec)
        reasons = []
        if rec["status"] in ("有效", "待核实", "冲突待裁定", "已被取代"):
            if expired(rec, today):
                reasons.append("超过核实有效期")
            reasons += [f"事件触发：{e['what']}" for e in events if hit_by_event(rec, e)]
        if reasons:
            if rec["status"] in ("有效", "已被取代"):
                rec["status"], rec["status_changed_at"] = "待核实", today
            notices.append({"id": rec["id"], "owner": rec["owner"], "why": reasons, "status": rec["status"]})
        out.append(rec)
    return out, notices


def duplicates(records):
    by_body = {}
    for r in records:
        if r["status"] != "已撤回":
            by_body.setdefault(r["source"]["body_sha256"], set()).add(r["id"])
    return [sorted(ids) for ids in by_body.values() if len(ids) > 1]


def main():
    from .registry import load, load_yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--today", default="2026-12-01", type=date.fromisoformat)
    args = ap.parse_args()
    records = load(args.data)
    _, notices = scan(records, args.today, load_yaml(args.data, "events.yaml", []))
    print(f"扫描日{args.today}：需核实{len(notices)}条；重复内容{len(duplicates(records))}组")
    for n in notices:
        print(f"{n['id']}　{n['owner']}　{n['status']}　{'；'.join(n['why'])}")


if __name__ == "__main__":
    main()
