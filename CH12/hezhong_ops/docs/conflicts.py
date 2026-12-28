"""冲突发现脚本（脚本三）：以型号、告警类别、参数名为键比对门限（12.3.6）。

只报告候选冲突，是否为版本差异、范围或口径不同由人工判断。
"""
import argparse
from itertools import combinations


def interval(spec):
    """">=3.0,<4.0"化为(3.0, 4.0)；“不限”“不适用”覆盖全部。"""
    lo, hi = 0.0, float("inf")
    if spec in ("不限", "不适用"):
        return lo, hi
    for part in spec.split(","):
        part = part.strip()
        if part.startswith(">="):
            lo = float(part[2:])
        elif part.startswith("<"):
            hi = float(part[1:])
    return lo, hi


def overlap(a, b):
    lo_a, hi_a = interval(a["firmware"])
    lo_b, hi_b = interval(b["firmware"])
    if max(lo_a, lo_b) >= min(hi_a, hi_b):
        return False
    if "不限" not in (a["region"], b["region"]) and a["region"] != b["region"]:
        return False
    x, y = a.get("hardware_batch"), b.get("hardware_batch")
    return not (x and y and x != y)


def find(records):
    table = {}
    for r in records:
        if r["status"] in ("已退役", "已撤回"):
            continue
        models = r["applies_to"].get("model")
        for p in r.get("params", []):
            for m in models if isinstance(models, list) else [models]:
                table.setdefault((m, p["alarm"], p["name"]), []).append((r, p))
    out = []
    for key, found in sorted(table.items()):
        for (ra, pa), (rb, pb) in combinations(found, 2):
            if ra["id"] == rb["id"] or not overlap(ra["applies_to"], rb["applies_to"]):
                continue
            if (pa["value"], pa["unit"]) != (pb["value"], pb["unit"]):
                out.append({"key": "|".join(key), "ids": sorted([ra["id"], rb["id"]]),
                            "values": [f"{pa['value']}{pa['unit']}", f"{pb['value']}{pb['unit']}"],
                            "cause": "单位或口径不同？" if pa["unit"] != pb["unit"] else "待人工判断"})
    return out


def unregistered(records, registered):
    done = {(c["key"], tuple(sorted(c["ids"]))) for c in registered}
    usable = [r for r in records if isinstance(r.get("applies_to"), dict) and "firmware" in r["applies_to"]]
    return [c for c in find(usable) if (c["key"], tuple(c["ids"])) not in done]


def main():
    from .registry import load, load_yaml
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", default="data")
    args = ap.parse_args()
    records = load(args.data)
    registered = load_yaml(args.data, "conflicts.yaml", [])
    new = unregistered(records, registered)
    print(f"候选冲突{len(find(records))}项，其中未登记{len(new)}项")
    for c in find(records):
        print(("未登记　" if c in new else "已登记　") + f"{c['key']}　{c['ids']}　{c['values']}　{c['cause']}")


if __name__ == "__main__":
    main()
