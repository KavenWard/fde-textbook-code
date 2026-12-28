from report import build
from synth import build as synth


def test_report_has_evidence_and_holds_back(tmp_path):
    synth(tmp_path)
    r = build(tmp_path)
    passed = [c for c in r["claims"] if not c["bad"]]
    assert passed and all(c["evs"] for c in passed)
    assert "无法确定时刻" in r["text"]                 # 无时区声明的记录不进时间线
    assert "温度高" not in r["text"]
    assert "待认定推断" in r["text"] and "可能与备件等待有关" not in r["text"]
    assert "净时长" in r["text"]


def test_duplicate_alarm_counted_once(tmp_path):
    synth(tmp_path)
    r = build(tmp_path)
    ids = [c["evs"][0]["source_id"] for c in r["claims"] if c["text"].endswith(("告警", "恢复"))]
    assert len(ids) == 5 == len(set(ids))


def test_reader_without_permission_sees_nothing(tmp_path):
    synth(tmp_path)
    r = build(tmp_path, reader=("public",))
    assert all(c["bad"] for c in r["claims"]) and "链路中断　告警" not in r["text"]


def test_unknown_site_is_not_reported(tmp_path):
    synth(tmp_path)
    assert build(tmp_path, site="E999")["route"] == "clarify"
