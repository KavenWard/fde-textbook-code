"""14.9实验的最小报告生成器：对象对应、统一时间的时间线、关键数字、待查事项，断言逐条带证据。
默认配置不调用任何模型（14.9.6）。运行：python report.py"""
import csv
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo

from alarm_pair import pair_alarms
from claim_check import check_claim
from er_normalize import exact_match
from evidence_capture import capture
from evidence_metrics import evidence_metrics
from net_time import merge_intervals, net_duration
from plan_run import run_plan
from route_check import validate_route
from time_norm import event_id, to_utc

DATA = Path(__file__).resolve().parent / "data"


class Sources:
    """证据来源：每行记录是一个带版本和访问标签的来源。"""

    def __init__(self, data):
        self.data, self.store = Path(data), {}

    def rows(self, name, label="internal"):
        with open(self.data / f"{name}.csv", encoding="utf-8", newline="") as f:
            for i, row in enumerate(csv.DictReader(f), 1):
                sid = f"{name}:{i}"
                self.store[sid] = {"version": "v1", "label": label,
                                   "text": json.dumps(row, ensure_ascii=False)}
                yield sid, row


def build(data=DATA, site="E173", start="2026-11-03 08:00:00", end="2026-11-03 17:30:00",
          reader=("internal",)):
    src = Sources(data)
    zones = json.loads((Path(data) / "timezones.json").read_text(encoding="utf-8"))
    register = {r["site_id"] for _, r in src.rows("register")}
    key, status = exact_match(site, register)
    link = "linked" if status == "matched" else status
    route, why = validate_route({"route": "timeline", "confidence": 1.0, "time_range": (start, end)},
                                [link], {"timeline"})
    if route != "timeline":
        return {"route": route, "reason": why, "text": f"未生成报告：{why}"}

    def utc(local, source):
        if source not in zones:
            return None
        found, st = to_utc(local, zones[source])
        return found[0] if st == "ok" else None

    lo, hi = utc(start, "tickets"), utc(end, "tickets")
    claims, pending = [], []

    def claim(text, sids, kind="fact", **extra):
        cid = f"C{len(claims) + 1:02d}"
        evs = [capture(src.store, s, 0, len(src.store[s]["text"]), cid) for s in sids]
        c = {"id": cid, "kind": kind, "text": text, "evs": evs, **extra}
        c["bad"] = check_claim(c, evs, src.store, set(reader), extra.get("inputs", ()))
        c["sup"] = None                      # 语义支持由专家抽检填写
        claims.append(c)

    def load_alarms():
        seen, events = set(), []
        for sid, r in src.rows("alarms"):
            if exact_match(r["site_raw"], register)[0] != key:
                continue
            eid = event_id(r["source"], r["source_key"], r["action"], r["local_time"])
            if eid in seen:
                continue
            seen.add(eid)
            t = utc(r["local_time"], r["source"])
            if t is None:
                pending.append(f"{r['source']}记录{r['source_key']}无法确定时刻，未进入时间线（{sid}）")
            elif lo <= t <= hi:
                events.append((t, key, r["type"], r["action"], sid))
        return sorted(events)

    def build_timeline(alarms):
        segs, stats = pair_alarms([e[:4] for e in alarms])
        for e in alarms:
            claim(f"{e[0].astimezone(ZoneInfo(zones['tickets'])):%H:%M:%S}　{e[2]}　{'告警' if e[3] == 'raise' else '恢复'}", [e[4]])
        for o in stats["orphan_events"]:
            pending.append(f"没有起点的恢复：{o[2]}")
        return segs

    def load_waits():
        out = []
        for sid, r in src.rows("spares"):
            out.append((sid, utc(r["wait_from"], "tickets"), utc(r["wait_to"], "tickets")))
        return out

    res = run_plan({"alarms": {"cap": "alarms", "deps": [], "args": {}},
                    "segs": {"cap": "timeline", "deps": ["alarms"], "args": {}},
                    "waits": {"cap": "waits", "deps": [], "args": {}}},
                   {"alarms": load_alarms, "timeline": build_timeline, "waits": load_waits})
    for name, (st, _) in res.items():
        if st != "ok":
            pending.append(f"分支{name}未完成：{st}")
    segs, waits = res["segs"][1] or [], res["waits"][1] or []
    closed = [s for s in segs if s["end"] is not None]
    if closed and waits:
        first, last = min(s["start"] for s in closed), max(s["end"] for s in closed)
        net = net_duration(first, last, [(a, b) for _, a, b in waits])
        total = (last - first) / timedelta(hours=1)
        hour = timedelta(hours=1)
        clipped = [(max(a, first), min(b, last)) for _, a, b in waits if a < last and b > first]
        parts = [total] + [-(b - a) / hour for a, b in merge_intervals(clipped)]   # 复算用的另一条路径
        alarm_ids = [c["evs"][0]["source_id"] for c in claims]
        claim(f"扣除等待后的净时长{net / timedelta(hours=1):.2f}小时（总时长{total:.2f}小时，"
              f"重叠的等待区间只扣一次）", alarm_ids + [s for s, _, _ in waits],
              kind="derived", op="sum", value=net / hour, inputs=parts)
    for sid, r in src.rows("tickets"):
        if exact_match(r["site_raw"], register)[0] == key:
            claim(f"工单{r['ticket_id']}记录：{r['note']}", [sid])
            pending.append(f"工单{r['ticket_id']}的文字与库存记录不一致，须人工核实")
    if segs:
        claim("链路中断可能与备件等待有关", [claims[0]["evs"][0]["source_id"]], kind="inference")
    for s in segs:
        if s["end"] is None:
            pending.append(f"{s['key'][1]}尚未恢复")

    passed = [c for c in claims if not c["bad"]]
    for c in claims:
        if c["bad"]:                     # 未通过的断言不进正文，也不照抄内容
            label = "待认定推断" if c["kind"] == "inference" else "断言"
            pending.append(f"{label}{c['id']}未通过校验：{'、'.join(c['bad'])}")
    lines = [f"# 故障复盘报告草稿（合成数据）", f"站点：{key}　时间范围：{start}至{end}（Asia/Shanghai）",
             "", "## 时间线、关键数字与记录"]
    lines += [f"- {c['text']}　［{c['id']}］" for c in passed]
    lines += ["", "## 待查事项"] + [f"- {p}" for p in pending]
    lines += ["", "## 证据清单"]
    lines += [f"- {c['id']}：" + "，".join(f"{e['source_id']}@{e['version']}" for e in c["evs"])
              for c in passed]
    lines += ["", "复盘结论由人作出。"]
    return {"route": route, "text": "\n".join(lines), "claims": claims, "pending": pending,
            "metrics": evidence_metrics(claims)}


if __name__ == "__main__":
    out = build()
    print(out["text"])
    print("\n证据链指标（拦截前）：", out.get("metrics"))
