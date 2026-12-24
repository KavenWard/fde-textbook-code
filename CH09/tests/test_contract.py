import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hezhong_ops.docs import quality_checks as qc
from hezhong_ops.docs import synth_export as se
from hezhong_ops.ingest import contract as ct

CONTRACT = Path(__file__).resolve().parents[1] / "hezhong_ops" / "ingest" / "contracts" / "trouble_tickets_export.yaml"


def _row(**kw):
    base = {"ticket_id": "TT-2026000001", "site_ref": "HZ-S-E-0001", "ne_id": "NE-BBU-000001",
            "status": "已关闭", "opened_at": "2026-01-01 08:00", "closed_at": "2026-01-01 10:00"}
    base.update(kw)
    return base


def test_clean_row_passes_everything():
    c = ct.load_contract(CONTRACT)
    assert all(r.failed == 0 for r in ct.check_rows(c, [_row()]))


def test_conditional_required_and_order():
    c = ct.load_contract(CONTRACT)
    res = ct.check_rows(c, [_row(closed_at=""), _row(ticket_id="TT-2026000002", closed_at="2025-12-31 10:00"),
                            _row(ticket_id="TT-2026000003", status="处理中", closed_at="")])
    cond = next(r for r in res if "已关闭或已完成时" in r.rule)
    assert (cond.population, cond.failed) == (2, 1)
    order = next(r for r in res if "不早于" in r.rule)
    assert (order.population, order.failed) == (1, 1)


def test_legacy_status_is_warn_not_error():
    c = ct.load_contract(CONTRACT)
    res = ct.check_rows(c, [_row(status="已完成")])
    assert next(r for r in res if "属于允许取值" in r.rule).failed == 0
    legacy = next(r for r in res if "旧取值" in r.rule)
    assert legacy.severity == "warn" and legacy.failed == 1


def test_header_check():
    c = ct.load_contract(CONTRACT)
    r = ct.check_header(c, ["ticket_id", "site_ref", "ne_id", "status", "opened_at", "extra_col"])
    assert r == {"missing": ["closed_at"], "extra": ["extra_col"]}


def test_contract_matches_quality_checks_on_synthetic_export(tmp_path):
    """契约条款与9.2的质量检查是两套独立实现，在同一份导出上应给出相同的数字。"""
    se.build_all(tmp_path)
    data, ctx, res = qc.run_all(tmp_path)
    old = {r.cid: (r.population, r.failed) for r in res}
    rows = ct.read_rows(tmp_path / "trouble_tickets.csv")
    c = ct.load_contract(CONTRACT)
    got = {r.rule: (r.population, r.failed) for r in ct.check_rows(c, rows)}
    assert got["site_ref不为空"] == old["T02"]
    assert got["site_ref符合约定写法"] == old["T07"]
    assert got["ne_id符合约定写法"] == old["T06"]
    assert got["status不为空"] == old["T03"]
    assert got["status不使用已停用的旧取值"] == old["T05"]
    assert got["status为已关闭或已完成时closed_at不为空"] == old["T04"]
    assert got["closed_at不早于opened_at"] == old["T08"]
    assert got["ticket_id在导出中只出现一次"] == old["T10"]
