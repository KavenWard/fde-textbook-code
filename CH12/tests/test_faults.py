"""核心故障注入（表12-14）及12.7.3通过条件。"""
import copy
import shutil
from datetime import date, timedelta
from pathlib import Path

import pytest

from hezhong_ops.docs import build, conflicts, gaps, ingest, reconcile, registry, scan
from hezhong_ops.docs.model import check_transition

ROOT = Path(__file__).resolve().parents[1]
TODAY = build.TODAY


@pytest.fixture(scope="module")
def data(tmp_path_factory):
    d = tmp_path_factory.mktemp("data")
    shutil.copytree(ROOT / "data" / "history", d / "history")
    build.build(d)
    return d


@pytest.fixture
def state(data):
    records = registry.load(data)
    cfl = registry.load_yaml(data, "conflicts.yaml", [])
    return records, cfl


def validate(records, cfl, previous=()):
    return registry.validate(records, build.APPROVERS, previous, cfl)


def get(records, cid):
    return next(r for r in records if r["id"] == cid)


def test_baseline_passes(state):
    records, cfl = state
    _, errors, downgraded = validate(records, cfl, copy.deepcopy(records))
    assert errors == [] and downgraded == []
    assert scan.duplicates(records) == [] and registry.cycles(records) == set()


def test_missing_owner_rejected(state):
    records, cfl = state
    get(records, "KB-DOC-0002")["owner"] = ""
    assert any("缺少负责人" in e for e in validate(records, cfl)[1])


def test_unknown_scope_is_downgraded_to_draft(state):
    records, cfl = state
    get(records, "KB-DOC-0002")["applies_to"]["firmware"] = "未知"
    out, errors, downgraded = validate(records, cfl)
    assert errors == [] and len(downgraded) == 1
    assert get(out, "KB-DOC-0002")["status"] == "草稿"
    assert reconcile.index_policy(get(out, "KB-DOC-0002"), TODAY) is None


def test_expired_entry_becomes_pending_and_high_risk_is_delisted(state):
    records, _ = state
    r = get(records, "KB-DOC-0002")
    r["last_verified"] = TODAY - timedelta(days=r["valid_days"] + 1)
    out, notices = scan.scan(records, TODAY)
    assert get(out, "KB-DOC-0002")["status"] == "待核实"
    assert reconcile.index_policy(get(out, "KB-DOC-0002"), TODAY) is None
    assert any(n["id"] == "KB-DOC-0002" for n in notices)


def test_event_triggers_verification(state):
    records, _ = state
    events = [{"device_class": "电源设备", "date": TODAY, "what": "设备软件升级"}]
    out, _ = scan.scan(records, TODAY, events)
    assert get(out, "KB-DOC-0002")["status"] == "待核实"
    assert get(out, "KB-DOC-0001")["status"] == "冲突待裁定"      # 保留原状态，另记到期事项


def test_supersede_cycle_rejected(state):
    records, cfl = state
    a, b = get(records, "KB-DOC-0002"), get(records, "KB-DOC-0003")
    a["supersedes"] = [{"id": b["id"], "version": b["version"]}]
    b["supersedes"] = [{"id": a["id"], "version": a["version"]}]
    assert sum("成环" in e for e in validate(records, cfl)[1]) == 2


def test_unregistered_conflict_is_reported_and_blocks_effective(state):
    records, _ = state
    for cid in ("KB-DOC-0001", "KB-DOC-0007"):
        get(records, cid)["status"] = "有效"
    found = conflicts.unregistered(records, [])
    assert {tuple(c["ids"]) for c in found} == {("KB-DOC-0001", "KB-DOC-0007")}
    assert any("尚未登记" in e for e in validate(records, [])[1])


def test_disjoint_scope_is_not_a_conflict(state):
    records, _ = state
    get(records, "KB-DOC-0001")["applies_to"]["firmware"] = ">=2.0,<3.0"
    assert conflicts.find(records) == []


def test_missing_level_rejected_and_not_searchable(state):
    records, cfl = state
    del get(records, "KB-DOC-0002")["access"]["level"]
    assert any("缺少密级" in e for e in validate(records, cfl)[1])
    assert reconcile.index_policy(get(records, "KB-DOC-0002"), TODAY) is None


def test_withdrawal_not_propagated_is_immediate(state):
    records, _ = state
    index = reconcile.build_index(records, TODAY)
    get(records, "KB-DOC-0002")["status"] = "已撤回"
    diffs = reconcile.reconcile(records, index, TODAY, cache=[{"content_id": "KB-DOC-0002"}])
    assert {d["level"] for d in diffs} == {"立即处理"} and len(diffs) == 2
    assert reconcile.reconcile(records, reconcile.build_index(records, TODAY), TODAY) == []


def test_tombstone_blocks_reimport(state):
    records, _ = state
    index = reconcile.build_index(records, TODAY, [{"id": "KB-DOC-0002"}])
    assert all(i["id"] != "KB-DOC-0002" for i in index)


def test_missing_index_entry_after_sync_limit(state):
    records, _ = state
    index = [i for i in reconcile.build_index(records, TODAY) if i["id"] != "KB-DOC-0002"]
    assert reconcile.reconcile(records, index, TODAY) == [{"id": "KB-DOC-0002", "kind": "漏建索引", "level": "修复"}]


def test_single_source_marked_verified_rejected(state):
    records, cfl = state
    get(records, "KB-EXP-0002")["evidence_status"] = "已核实"
    assert any("单一来源" in e for e in validate(records, cfl)[1])


def test_new_entry_without_reviewer_rejected(state):
    records, cfl = state
    new = copy.deepcopy(get(records, "KB-DOC-0002"))
    new.update(id="KB-DOC-0099", reviewer="", params=[])
    assert any("无审核人" in e for e in validate(records + [new], cfl, records)[1])


@pytest.mark.parametrize("old", ["已退役", "已撤回"])
def test_retired_or_withdrawn_cannot_return(old):
    assert check_transition(old, "有效", "David", build.APPROVERS)


def test_approver_without_permission_rejected(state):
    records, cfl = state
    previous = copy.deepcopy(records)
    r = get(records, "KB-DOC-0002")
    r.update(status="已退役", approver="Tom")
    assert any("批准人无权限" in e for e in validate(records, cfl, previous)[1])


def test_path_change_is_not_a_new_document(state, data):
    records, _ = state
    items = registry.load_yaml(data, "source_list.yaml", [])
    moved = dict(items[1], path="archive/moved.txt")
    moved.pop("id")
    out = ingest.collect(records, [moved] + items[:1] + items[2:])
    assert out["new"] == [] and out["duplicate"] == [{"path": "archive/moved.txt", "same_as": items[1]["id"]}]


def test_permission_change_is_synced_when_body_unchanged(state, data):
    records, _ = state
    items = registry.load_yaml(data, "source_list.yaml", [])
    items[0]["access_level"] = "受限"
    out = ingest.collect(records, items)
    assert items[0]["id"] in out["unchanged"]
    assert out["sync"] == [{"id": items[0]["id"], "field": "access.level", "to": "受限"}]


def test_holdout_reports_never_ingested(state):
    records, _ = state
    assert sum(r["content_type"] == "案例与复盘" for r in records) == 20


def test_gap_counts_and_askers_are_separate(state, data):
    records, _ = state
    signals = [{"question": "光缆中断找谁", "time": "2026-11-27 10:00", "role": "一线", "hit_id": "",
                "asker": "u1", "impact": "高"}] * 3
    g = gaps.group(signals, records, {"传输": ["光缆"]})[0]
    assert (g["count"], g["askers"], g["type"]) == (3, 1, "无来源")
    assert g["respond_by"] == date(2026, 12, 2)          # 周五提出，三个工作日
    assert gaps.should_reopen(date(2026, 11, 1), date(2026, 12, 1))
    assert not gaps.should_reopen(date(2026, 11, 1), date(2026, 12, 2))
