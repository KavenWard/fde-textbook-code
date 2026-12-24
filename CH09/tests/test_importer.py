"""导入模块的测试：对账守恒、幂等、顺序、冲突、撤回与删除、恢复后重新应用墓碑。"""
import csv
import shutil
from pathlib import Path

import pytest

from hezhong_ops.ingest.importer import Importer, CLASSES

EXPORT = Path(__file__).resolve().parent.parent / "data" / "synth_export" / "trouble_tickets.csv"
HEAD = ["ticket_id", "site_ref", "ne_id", "status", "opened_at", "closed_at"]


def ticket(n, status="处理中", closed=""):
    return {"ticket_id": f"TT-{2026000000 + n:010d}", "site_ref": "HZ-S-E-0001", "ne_id": "NE-BBU-000001",
            "status": status, "opened_at": "2026-05-01 08:00", "closed_at": closed}


def write(path, rows, head=HEAD):
    with open(path, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=head)
        w.writeheader()
        w.writerows(rows)
    return path


def counts(rep):
    return {c: rep[c] for c in CLASSES}


def test_synthetic_export_reconciles(tmp_path):
    rep = Importer(tmp_path / "w").import_file(EXPORT, "2026-11-09 02:00")
    assert rep["input_rows"] == 3000 and rep["reconciled"]
    assert sum(rep[c] for c in CLASSES) == 3000
    assert counts(rep) == {"接受": 2857, "重放": 9, "冲突": 6, "隔离": 128}


def test_same_batch_twice_changes_nothing(tmp_path):
    imp = Importer(tmp_path / "w")
    imp.import_file(EXPORT, "2026-11-09 02:00")
    before = (imp.published_digests(), len(imp.versions()))
    rep = imp.import_file(EXPORT, "2026-11-09 02:00")
    assert rep["status"].startswith("批次已导入过")
    assert (imp.published_digests(), len(imp.versions())) == before


def test_same_content_in_new_file_is_replay(tmp_path):
    imp = Importer(tmp_path / "w")
    imp.import_file(EXPORT, "2026-11-09 02:00")
    n = len(imp.versions())
    rows = list(csv.DictReader(open(EXPORT, encoding="utf-8")))
    again = write(tmp_path / "again.csv", list(reversed(rows)))          # 行序不同，文件字节不同
    rep = imp.import_file(again, "2026-11-10 02:00")
    assert rep["接受"] == 0 and rep["重放"] == 2857 + 9
    assert len(imp.versions()) == n                                       # 不产生第二份逻辑记录


def test_newer_export_updates_and_older_does_not_overwrite(tmp_path):
    imp = Importer(tmp_path / "w")
    imp.import_file(write(tmp_path / "a.csv", [ticket(1), ticket(2)]), "2026-11-01 02:00")
    done = ticket(1, "已关闭", "2026-05-02 09:00")
    rep = imp.import_file(write(tmp_path / "b.csv", [done, ticket(2)]), "2026-11-02 02:00")
    assert rep["accepted_update"] == 1 and rep["重放"] == 1
    assert imp.latest()[done["ticket_id"]]["status"] == "已关闭"
    stale = write(tmp_path / "c.csv", [ticket(1, "已解决"), ticket(2)])   # 晚到的旧导出，内容与较新状态不同
    rep = imp.import_file(stale, "2026-11-01 12:00")
    assert rep["冲突"] == 1 and rep["接受"] == 0
    assert imp.latest()[done["ticket_id"]]["status"] == "已关闭"           # 较新状态没有被覆盖
    assert sum(counts(rep).values()) == rep["input_rows"]


def test_conflict_in_one_batch_publishes_neither(tmp_path):
    imp = Importer(tmp_path / "w")
    a, b = ticket(1, "已解决"), ticket(1, "已关闭", "2026-05-02 09:00")
    rep = imp.import_file(write(tmp_path / "a.csv", [a, b, ticket(2)]), "2026-11-01 02:00")
    assert rep["冲突"] == 2 and rep["接受"] == 1
    assert a["ticket_id"] not in imp.published_digests()


def test_quarantine_keeps_reference_not_row(tmp_path):
    imp = Importer(tmp_path / "w")
    bad = ticket(3)
    bad["status"] = ""
    rep = imp.import_file(write(tmp_path / "a.csv", [ticket(1), bad]), "2026-11-01 02:00")
    assert rep["隔离"] == 1
    q = list(csv.DictReader(open(next((tmp_path / "w" / "quarantine").glob("*.csv")), encoding="utf-8")))
    assert list(q[0].keys()) == ["batch_id", "line", "ticket_id", "reasons"] and q[0]["line"] == "3"


def test_unapproved_column_rejects_whole_batch(tmp_path):
    imp = Importer(tmp_path / "w")
    rows = [dict(ticket(1), customer_phone="x")]
    rep = imp.import_file(write(tmp_path / "a.csv", rows, HEAD + ["customer_phone"]), "2026-11-01 02:00")
    assert rep["status"] == "整批拒收" and rep["extra_columns"] == ["customer_phone"]
    assert not (tmp_path / "w" / "raw").exists() and imp.versions() == []


def test_withdraw_removes_traces_and_blocks_old_replay(tmp_path):
    imp = Importer(tmp_path / "w")
    rows = [ticket(1), ticket(2), ticket(3, "已解决")]
    imp.import_file(write(tmp_path / "a.csv", rows), "2026-11-01 02:00")
    key = rows[2]["ticket_id"]
    assert imp.find_traces(key)
    imp.withdraw(key, "按主体请求删除", "REQ-0001（示意）", "2026-11-03 10:00")
    assert key not in imp.published_digests() and imp.find_traces(key) == []
    old = write(tmp_path / "old.csv", rows + [ticket(4)])                  # 旧导出再次送来，内容含已撤回的记录
    rep = imp.import_file(old, "2026-11-04 02:00")
    assert rep["tombstone_hits"] == 1 and rep["隔离"] == 1
    assert key not in imp.published_digests() and imp.find_traces(key) == []


def test_restore_from_backup_reapplies_tombstones(tmp_path):
    imp = Importer(tmp_path / "w")
    rows = [ticket(1), ticket(2)]
    imp.import_file(write(tmp_path / "a.csv", rows), "2026-11-01 02:00")
    backup = tmp_path / "backup"
    shutil.copytree(tmp_path / "w", backup)                                # 删除之前做的备份
    key = rows[1]["ticket_id"]
    imp.withdraw(key, "误开工单", "撤回-0001（示意）", "2026-11-03 10:00")
    shutil.copy(tmp_path / "w" / "tombstones.csv", tmp_path / "tomb_kept.csv")
    shutil.rmtree(tmp_path / "w")
    shutil.copytree(backup, tmp_path / "w")                                # 整体恢复到旧备份，墓碑登记也回到旧状态
    shutil.copy(tmp_path / "tomb_kept.csv", tmp_path / "w" / "tombstones.csv")   # 墓碑登记单独保存、单独恢复
    imp = Importer(tmp_path / "w")
    assert imp.find_traces(key)                                            # 旧备份把记录带了回来
    assert imp.reapply_tombstones() == 1
    assert imp.find_traces(key) == [] and key not in imp.published_digests()


def test_published_can_be_rebuilt_from_raw(tmp_path):
    imp = Importer(tmp_path / "w")
    imp.import_file(EXPORT, "2026-11-09 02:00")
    before = imp.published_digests()
    shutil.rmtree(tmp_path / "w" / "published")
    imp.publish()
    assert imp.published_digests() == before
    assert imp.rebuild() == before                                         # 只用原始留存和墓碑登记重放，结果一致


def test_rebuild_matches_after_withdrawal(tmp_path):
    imp = Importer(tmp_path / "w")
    imp.import_file(EXPORT, "2026-11-09 02:00")
    key = next(iter(imp.published_digests()))
    imp.withdraw(key, "撤回", "REQ（示意）", "2026-11-10 10:00")
    assert imp.rebuild() == imp.published_digests() and imp.find_traces(key) == []
