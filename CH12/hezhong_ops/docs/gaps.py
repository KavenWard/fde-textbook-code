"""缺口脚本（脚本五）：按词表关键词做基线归类，汇总频次、提问人数与指派（12.5）。

输入data/gaps.csv。提问文本须已去标识；asker是不可回指个人的代号。
用法：python -m hezhong_ops.docs.gaps [--data data] [--today 2026-12-01]
"""
import argparse
import csv
import re
from datetime import date, timedelta
from pathlib import Path

PII = re.compile(r"1\d{10}|[\w.]+@[\w.]+|(Tom|Alice|Bob|David|Emma|Frank)")
IMPACT = {"高": 3, "中": 2, "低": 1}
RESPONSE_DAYS = {"高": 3, "其他": 10}
REOPEN_DAYS = 30
OWNER = {"无来源": "内容负责人", "已过期": "内容负责人", "冲突待裁定": "裁定人",
         "权限读不到": "访问审批人", "表述太笼统": "内容负责人"}
ROLE_LEVELS = {"一线": {"内部"}, "主管": {"内部", "受限"}}


def deidentify(text):
    return PII.sub("［已去标识］", text)


def classify(signal, records):
    """表12-12的五类缺口，按命中的内容标识与登记状态判定。"""
    hit = next((r for r in records if r["id"] == signal.get("hit_id")), None)
    if hit is None or hit["status"] in ("草稿", "已退役", "已撤回"):
        return "无来源"
    if hit["status"] == "待核实":
        return "已过期"
    if hit["status"] == "冲突待裁定":
        return "冲突待裁定"
    if hit["access"]["level"] not in ROLE_LEVELS.get(signal["role"], {"内部"}):
        return "权限读不到"
    return "表述太笼统"


def add_workdays(start, n):
    d = start
    while n:
        d += timedelta(days=1)
        if d.weekday() < 5:          # 只跳过周末，节假日需另接日历
            n -= 1
    return d


def group(signals, records, vocabulary):
    groups = {}
    for s in signals:
        topic = next((t for t, words in vocabulary.items() if any(w in s["question"] for w in words)), "未归类")
        key = (topic, classify(s, records))
        g = groups.setdefault(key, {"topic": topic, "type": key[1], "count": 0, "askers": set(),
                                    "impact": "低", "first": s["time"], "questions": []})
        g["count"] += 1
        g["askers"].add(s["asker"])
        g["first"] = min(g["first"], s["time"])
        g["questions"].append(deidentify(s["question"]))
        if IMPACT[s["impact"]] > IMPACT[g["impact"]]:
            g["impact"] = s["impact"]
    out = []
    for g in groups.values():
        g["askers"] = len(g["askers"])
        g["priority"] = g["askers"] * IMPACT[g["impact"]]     # 排序以提问人数为主
        g["assignee"] = OWNER[g["type"]]
        days = RESPONSE_DAYS["高" if g["impact"] == "高" else "其他"]
        g["respond_by"] = add_workdays(date.fromisoformat(g["first"][:10]), days)
        out.append(g)
    return sorted(out, key=lambda g: (-g["priority"], -g["count"], g["topic"]))


def should_reopen(closed_on, signal_date):
    return 0 <= (signal_date - closed_on).days <= REOPEN_DAYS


def main():
    from .registry import load, load_yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    ap.add_argument("--today", default="2026-12-01", type=date.fromisoformat)
    args = ap.parse_args()
    with open(Path(args.data, "gaps.csv"), encoding="utf-8") as f:
        signals = list(csv.DictReader(f))
    for g in group(signals, load(args.data), load_yaml(args.data, "vocabulary.yaml", {})):
        late = "　已超响应时限" if g["respond_by"] < args.today else ""
        print(f"优先级{g['priority']}　{g['topic']}　{g['type']}　提问{g['count']}次/{g['askers']}人　"
              f"指派{g['assignee']}　响应期限{g['respond_by']}{late}")


if __name__ == "__main__":
    main()
