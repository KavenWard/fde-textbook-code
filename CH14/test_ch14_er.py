import math
from er_normalize import normalize_site, exact_match
from er_fs import LEVELS, weight, total_weight, probability, decide

def test_normalize_variants():
    for raw in ["HZ-S-E-0173", "E173", "e173", " 东区173站 ", "HZ-S-E-173"]:
        assert normalize_site(raw) == "HZ-S-E-0173"

def test_normalize_does_not_guess():
    for raw in ["173", "东区", "南区9站", "E17A3", ""]:
        assert normalize_site(raw) is None

def test_exact_match_status():
    reg = {"HZ-S-E-0173"}
    assert exact_match("E173", reg) == ("HZ-S-E-0173", "matched")
    assert exact_match("E999", reg) == ("HZ-S-E-0999", "not_in_register")
    assert exact_match("东城", reg) == (None, "unparsed")

def test_levels_are_distributions():
    for f, lv in LEVELS.items():
        assert abs(sum(m for m, _ in lv.values()) - 1) < 1e-9, f
        assert abs(sum(u for _, u in lv.values()) - 1) < 1e-9, f

def test_missing_gives_zero_weight():
    assert weight("编号", "缺失") == 0 and weight("坐标", "缺失") == 0

PAIRS = {
 "甲": {"编号": "缺失", "名称": "相似", "坐标": "200米内", "站型": "一致"},
 "乙": {"编号": "缺失", "名称": "相似", "坐标": "缺失",   "站型": "一致"},
 "丙": {"编号": "缺失", "名称": "相似", "坐标": "200米外", "站型": "不一致"},
}
def test_three_pairs_three_tiers():
    got = {k: decide(total_weight(v)) for k, v in PAIRS.items()}
    assert got == {"甲": "接受", "乙": "复核", "丙": "拒绝"}

def test_threshold_from_cost():
    c_fm, c_fu, c_r = 100, 10, 1
    accept = 1 - c_r / c_fm
    reject = c_r / c_fu
    assert abs(accept - 0.99) < 1e-12 and abs(reject - 0.10) < 1e-12
    assert abs(math.log2(accept / (1 - accept)) - 6.629) < 1e-3
    assert abs(math.log2(reject / (1 - reject)) + 3.170) < 1e-3
