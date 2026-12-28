"""运营指标（表12-13中能由登记表与对账结果直接计算的部分）。"""
from datetime import timedelta

from .model import SEARCHABLE

REQUIRED = ("id", "version", "title", "content_type", "status", "source", "owner", "approver",
            "reviewer", "applies_to", "effective_date", "last_verified", "valid_days", "access")


def ratio(a, b):
    return f"{a}/{b}" + (f"（{a / b:.1%}）" if b else "")


def metrics(records, today, diffs=(), log=(), period_days=90):
    live = [r for r in records if r["status"] in SEARCHABLE]
    complete = sum(all(r.get(k) not in (None, "", []) for k in REQUIRED) for r in live)
    stale = sum(r["last_verified"] + timedelta(days=r["valid_days"]) < today for r in live)
    conflicted = [r for r in live if r["status"] == "冲突待裁定"]
    start = today - timedelta(days=period_days)
    due = [x for x in log if start <= x["due"] <= today]      # 统计期内到期应核实的
    on_time = sum(bool(x["done"] and x["done"] <= x["due"] and x["source"] and x["version"] and x["conclusion"])
                  for x in due)                                # 按期且证据齐全
    return {
        "登记完整率": ratio(complete, len(live)),
        "过期率": ratio(stale, len(live)),
        "冲突待裁定数": len(conflicted),
        "冲突最长等待天数": max(((today - r["status_changed_at"]).days for r in conflicted), default=0),
        "单一来源条目占比": ratio(sum(r["evidence_status"] == "单一来源" for r in live), len(live)),
        "对账差异数": len(diffs),
        "核实按期率（须另抽查证据）": ratio(on_time, len(due)),
    }


def main():
    from datetime import date
    from .registry import load, load_yaml
    for k, v in metrics(load("data"), date(2026, 12, 1), log=load_yaml("data", "verification_log.yaml", [])).items():
        print(f"{k}：{v}")


if __name__ == "__main__":
    main()
