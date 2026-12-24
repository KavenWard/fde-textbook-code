from pathlib import Path

from hezhong_ops.docs import quality_report as qr, quality_checks as qc

EXPORT = Path(__file__).resolve().parents[1] / "data" / "synth_export"


def test_thresholds_cover_every_check_and_conclusions_follow_them():
    ids = {c.cid for c in qc.CHECKS} | {c.cid for c in qc.UNIQUES}
    rows, meta = qr.build(EXPORT)
    assert {r["编号"] for r in rows} == ids and len(rows) == 14
    for r in rows:
        assert (r["结论"] == "达标") == (r["不满足比例"] <= r["阈值"])
    assert meta["阈值状态"] == "草拟"


def test_synthetic_conclusions():
    rows, _ = qr.build(EXPORT)
    assert sum(r["结论"] == "达标" for r in rows) == 6 and sum(r["结论"] == "未达标" for r in rows) == 8
