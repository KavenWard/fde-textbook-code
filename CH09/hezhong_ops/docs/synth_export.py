"""随书合成导出数据：故障工单与资源台账的示意导出。

数据由固定种子生成，各类问题的行数在代码中直接给出，便于核对。
这些数据只用于演示质量检查的写法与报告，不代表合众通信真实数据的质量。
字段名按表的用途设定，真实字段名以访问获批后的表结构为准。
"""
import csv
import random
from datetime import datetime, timedelta
from pathlib import Path

SEED = 20261109
AREAS = {"E": (1, 200), "S": (201, 400), "W": (401, 600), "N": (601, 800)}
AREA_CN = {"E": "东区", "S": "南区", "W": "西区", "N": "北区"}
ACTIVE_TYPES = ["BBU", "RRU", "TRN", "PWR", "ACU"]
RETIRED_TYPE = "MWX"

# 工单导出中各类问题的行数（作用于 2988 个不同的工单编号）
N_UNIQUE = 2988
SITE_FORMS = {"standard": 2088, "short": 480, "long": 330, "blank": 60, "unreadable": 30}
STATUS_COUNTS = {"新建": 45, "处理中": 210, "已解决": 1140, "已关闭": 1518, "已完成": 60, "": 15}
N_CLOSED_BLANK = 36        # 状态为已关闭或已完成，但关闭时间为空
N_CLOSED_EARLY = 7         # 关闭时间早于开单时间
N_NE_MALFORMED = 14        # 网元编号写法不合规
N_NE_MISSING = 41          # 写法合规，但台账中没有
N_STD_NOT_IN_LEDGER = 9    # 标准写法的站点编号，台账中没有
N_ALT_SERIAL_OUT = 10      # 非标准写法，序号超出台账范围
N_ALT_AREA_MISMATCH = 8    # 非标准写法，区域与序号不符
N_DUP_IDENTICAL = 9        # 重复的工单编号，内容完全相同
N_DUP_CONFLICT = 3         # 重复的工单编号，内容不同


def site_id(area, serial):
    return f"HZ-S-{area}-{serial:04d}"


def area_of(serial):
    for a, (lo, hi) in AREAS.items():
        if lo <= serial <= hi:
            return a
    raise ValueError(serial)


def build_ledger(rng):
    sites = [{"site_id": site_id(area_of(s), s), "area_code": area_of(s)} for s in range(1, 801)]
    types = [{"type_code": t, "active": "1"} for t in ACTIVE_TYPES] + [{"type_code": RETIRED_TYPE, "active": "0"}]
    elements = []
    for i in range(1, 3201):
        # 前 800 个网元保证每个站点至少有一个，其余随机分布
        s = i if i <= 800 else rng.randint(1, 800)
        t = RETIRED_TYPE if i > 3162 else ACTIVE_TYPES[i % len(ACTIVE_TYPES)]
        elements.append({"ne_id": f"NE-{t}-{i:06d}", "site_id": site_id(area_of(s), s), "type_code": t})
    # 台账自身的问题：5 个网元缺站点，2 个网元编号重复
    for e in rng.sample(elements[800:3162], 5):
        e["site_id"] = ""
    for e in rng.sample(elements[:3162], 2):
        elements.append(dict(e))
    return sites, types, elements


def short_form(site):
    area, serial = site.split("-")[2], int(site.split("-")[3])
    return f"{area}{serial}"


def long_form(site):
    area, serial = site.split("-")[2], int(site.split("-")[3])
    return f"{AREA_CN[area]}{serial}站"


def build_tickets(rng, elements):
    valid = [e for e in elements[:3200] if e["site_id"]]
    seqs = sorted(rng.sample(range(1, 4001), N_UNIQUE))
    t0 = datetime(2026, 1, 1)
    rows = []
    for q in seqs:
        e = rng.choice(valid)
        rows.append({
            "ticket_id": f"TT-2026{q:06d}", "site_ref": e["site_id"], "ne_id": e["ne_id"], "status": "",
            "opened_at": t0 + timedelta(minutes=rng.randint(0, 181 * 24 * 60)), "closed_at": "",
        })
    idx = list(range(N_UNIQUE))
    rng.shuffle(idx)
    # 状态
    pos = 0
    for st, n in STATUS_COUNTS.items():
        for i in idx[pos:pos + n]:
            rows[i]["status"] = st
        pos += n
    closed_like = [r for r in rows if r["status"] in ("已关闭", "已完成")]
    for r in closed_like:
        r["closed_at"] = r["opened_at"] + timedelta(hours=rng.randint(2, 200))
    pick = rng.sample(closed_like, N_CLOSED_BLANK + N_CLOSED_EARLY)
    for r in pick[:N_CLOSED_BLANK]:
        r["closed_at"] = ""
    for r in pick[N_CLOSED_BLANK:]:
        r["closed_at"] = r["opened_at"] - timedelta(hours=rng.randint(1, 48))
    # 网元编号问题
    pick = rng.sample(rows, N_NE_MALFORMED + N_NE_MISSING)
    bad_forms = ["NE-BBU-412", "BBU-000412", "NE-RRU-00412", "NE-XYZ-000412", "ne-bbu-000412", "NE-PWR-0004"]
    for k, r in enumerate(pick[:N_NE_MALFORMED]):
        r["ne_id"] = bad_forms[k % len(bad_forms)]
    for k, r in enumerate(pick[N_NE_MALFORMED:]):
        r["ne_id"] = f"NE-BBU-{900000 + k:06d}"
    # 站点引用的写法
    order = list(range(N_UNIQUE))
    rng.shuffle(order)
    pos, forms = 0, {}
    for form, n in SITE_FORMS.items():
        for i in order[pos:pos + n]:
            forms[i] = form
        pos += n
    for i, r in enumerate(rows):
        std = r["site_ref"]
        f = forms[i]
        r["site_ref"] = {"standard": std, "short": short_form(std), "long": long_form(std), "blank": "",
                         "unreadable": rng.choice(["待查", "见描述", "同上"])}[f]
        r["_form"] = f
    std_rows = [r for r in rows if r["_form"] == "standard"]
    alt_rows = [r for r in rows if r["_form"] in ("short", "long")]
    for k, r in enumerate(rng.sample(std_rows, N_STD_NOT_IN_LEDGER)):
        r["site_ref"] = site_id("E", 931 + k)
    chosen = rng.sample(alt_rows, N_ALT_SERIAL_OUT + N_ALT_AREA_MISMATCH)
    for k, r in enumerate(chosen[:N_ALT_SERIAL_OUT]):
        r["site_ref"] = f"E{861 + k}" if r["_form"] == "short" else f"东区{861 + k}站"
    for r in chosen[N_ALT_SERIAL_OUT:]:
        # 区域字母与序号不符：序号 1–200 属于 E，这里写成 W
        serial = rng.randint(1, 200)
        r["site_ref"] = f"W{serial}" if r["_form"] == "short" else f"西区{serial}站"
    # 重复的工单编号
    dups = rng.sample(rows, N_DUP_IDENTICAL + N_DUP_CONFLICT)
    extra = []
    for k, r in enumerate(dups):
        c = dict(r)
        if k >= N_DUP_IDENTICAL:
            c["status"] = "已关闭" if r["status"] != "已关闭" else "处理中"
        extra.append(c)
    rows.extend(extra)
    rng.shuffle(rows)
    return rows


def fmt(v):
    return v.strftime("%Y-%m-%d %H:%M") if isinstance(v, datetime) else v


def write_csv(path, rows, fields):
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: fmt(r.get(k, "")) for k in fields})


def build_all(outdir):
    rng = random.Random(SEED)
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    sites, types, elements = build_ledger(rng)
    tickets = build_tickets(rng, elements)
    write_csv(out / "sites.csv", sites, ["site_id", "area_code"])
    write_csv(out / "element_types.csv", types, ["type_code", "active"])
    write_csv(out / "network_elements.csv", elements, ["ne_id", "site_id", "type_code"])
    write_csv(out / "trouble_tickets.csv", tickets, ["ticket_id", "site_ref", "ne_id", "status", "opened_at", "closed_at"])
    return out


if __name__ == "__main__":
    import sys
    print(build_all(sys.argv[1] if len(sys.argv) > 1 else "data/synth_export"))
