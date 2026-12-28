from datetime import datetime, timezone
from er_link import link_sites
from time_norm import to_utc, event_id
from time_check import suspect_offset, violation_rate

REG = {f"HZ-S-E-{i:04d}" for i in range(1, 401)}
TEXT = "E173站的电源故障；更换型号E173的板卡；东区999站未收录；E52已处理；HZ-S-E-0173机房巡检；NE173"


def test_link_statuses():
    r = link_sites(TEXT, REG)
    assert [x["status"] for x in r] == ["linked", "not_site", "not_in_register", "ambiguous", "linked"]
    assert r[0]["canonical"] == r[4]["canonical"] == "HZ-S-E-0173"
    assert r[3]["canonical"] is None and r[2]["canonical"] == "HZ-S-E-0999"


def test_span_anchors_original_text():
    for x in link_sites(TEXT, REG):
        s, e = x["span"]
        assert TEXT[s:e] == x["raw"]


def test_ocr_neighbours_density():
    base = "0173"
    nb = [base[:i] + d + base[i + 1:] for i in range(4) for d in "0123456789" if d != base[i]]
    assert len(nb) == 36
    assert sum(1 for v in nb if 1 <= int(v) <= 400) == 21
    assert round(36 * 399 / 9999, 1) == 1.4          # 随机发放时的期望


def test_to_utc_ok_and_case():
    c, st = to_utc("2026-03-05 10:07:00", "Asia/Shanghai")
    assert st == "ok" and c == [datetime(2026, 3, 5, 2, 7, tzinfo=timezone.utc)]
    alarm = datetime(2026, 3, 5, 2, 3, tzinfo=timezone.utc)
    assert (c[0] - alarm).total_seconds() == 240            # 修正后相差4分钟
    naive = datetime(2026, 3, 5, 10, 7) - datetime(2026, 3, 5, 2, 3)
    assert naive.total_seconds() == 484 * 60                # 直接相减为8小时4分


def test_to_utc_dst():
    c, st = to_utc("2024-03-10 02:30:00", "America/New_York")
    assert st == "nonexistent"
    c, st = to_utc("2024-11-03 01:30:00", "America/New_York")
    assert st == "ambiguous" and [x.hour for x in c] == [5, 6]


def test_event_id_idempotent():
    a = event_id("noc", "A-001", "raised", "2026-03-05 02:03:00")
    assert a == event_id("noc", "A-001", "raised", "2026-03-05 02:03:00")
    assert a != event_id("noc", "A-001", "raised", "2026-03-05 02:04:00")
    assert len(a) == 64


def test_suspect_offset():
    delays = [3 + 7 * i for i in range(40)]
    assert suspect_offset([d + 480 for d in delays]) == 8
    assert suspect_offset([d - 300 for d in delays]) == -5
    assert suspect_offset(delays) == 0
    assert suspect_offset([d + 480 for d in delays][::-1]) == 8


def test_violation_rate():
    assert violation_rate([(1, 2), (3, 2), (5, 9), (7, 8)]) == 0.25


def test_link_metrics_example():
    linkable, nil = 270, 30
    linked_ok, linked_wrong_linkable, rejected_nil_ok = 252, 8, 28
    linked_total = linked_ok + linked_wrong_linkable + (nil - rejected_nil_ok)
    rejected_total = 300 - linked_total
    assert linked_total == 262 and rejected_total == 38
    assert round(linked_ok / linked_total, 3) == 0.962
    assert round(linked_ok / linkable, 3) == 0.933
    assert round(rejected_nil_ok / nil, 3) == 0.933
    assert round((linked_total - linked_ok) / linked_total, 3) == 0.038
    assert rejected_total - rejected_nil_ok == 10      # 应链接却被拒识


def test_lowercase_site_mentions_are_detected():
    """表14-27“编号被改写”：大小写混用的写法应能检出并归一。"""
    from er_link import link_sites
    out = link_sites("e521站告警，hz-s-w-0007机房断电", {"HZ-S-E-0521", "HZ-S-W-0007"})
    assert [(r["canonical"], r["status"]) for r in out] == [
        ("HZ-S-E-0521", "linked"), ("HZ-S-W-0007", "linked")]
