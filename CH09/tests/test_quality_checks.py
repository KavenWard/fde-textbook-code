import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hezhong_ops.docs import synth_export as se
from hezhong_ops.docs import quality_checks as qc


def test_site_candidate():
    assert qc.site_candidate("E173") == "HZ-S-E-0173"
    assert qc.site_candidate("东区173站") == "HZ-S-E-0173"
    assert qc.site_candidate("待查") is None


def test_small_example():
    ctx = {"sites": {"HZ-S-E-0173"}, "ne_ids": {"NE-BBU-000412"}, "active_types": {"BBU"}}
    rows = [{"ticket_id": "TT-1", "site_ref": "E173", "ne_id": "NE-BBU-000412", "status": "已关闭",
             "opened_at": "2026-01-01 08:00", "closed_at": ""}]
    chk = next(c for c in qc.CHECKS if c.cid == "T04")
    res = qc.run_check(chk, rows, ctx)
    assert (res.population, res.failed) == (1, 1)
    chk = next(c for c in qc.CHECKS if c.cid == "T07")
    assert qc.run_check(chk, rows, ctx).failed == 1


def test_synthetic_numbers(tmp_path):
    se.build_all(tmp_path)
    data, ctx, res = qc.run_all(tmp_path)
    by = {r.cid: r for r in res}
    assert len(data["trouble_tickets"]) == 3000
    assert by["T10"].failed == 24 and by["T10"].extra == "重复编号12个"
    assert by["L04"].failed == 0
    forms = qc.classify_site_refs(data["trouble_tickets"], ctx)
    assert sum(forms.values()) == 3000
    assert qc.duplicate_profile(data["trouble_tickets"], "ticket_id") == (12, 9, 3)


def test_deterministic(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    se.build_all(a); se.build_all(b)
    assert (a / "trouble_tickets.csv").read_bytes() == (b / "trouble_tickets.csv").read_bytes()
