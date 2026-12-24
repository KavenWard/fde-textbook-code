import shutil
from pathlib import Path

import yaml

from hezhong_ops.docs import build_dictionary as bd

ROOT = Path(__file__).resolve().parents[1] / "hezhong_ops"


def test_every_contract_field_has_an_entry_and_all_start_unconfirmed():
    entries, stale = bd.build()
    contract = bd._load(bd.CONTRACT)
    names = {e["字段"] for e in entries if e["表"] == "trouble_tickets" and e["确认状态"] != "未申请"}
    assert names == {f["name"] for f in contract["fields"]} and stale == []
    assert {e["确认状态"] for e in entries if e["契约版本"] != "—"} == {"待确认"}


def test_sensitive_fields_are_listed_as_not_imported():
    entries, _ = bd.build()
    rows = {(e["表"], e["字段"]): e for e in entries if e["确认状态"] == "未申请"}
    assert ("engineers", "performance_score") in rows and rows[("engineers", "performance_score")]["敏感级别"] == "严格受限"


def test_confirmed_entry_turns_into_review_when_definition_changes(tmp_path):
    contract = bd._load(bd.CONTRACT)
    status = bd._load(bd.STATUS)
    f = next(x for x in contract["fields"] if x["name"] == "status")
    status["fields"]["trouble_tickets.status"].update(state="已确认", confirmed_digest=bd.definition_digest(f))
    sp = tmp_path / "status.yaml"
    sp.write_text(yaml.safe_dump(status, allow_unicode=True), encoding="utf-8")
    st = {e["字段"]: e["确认状态"] for e in bd.build(status_path=sp)[0]}
    assert st["status"] == "已确认"
    f["allowed"] = f["allowed"] + ["已挂起"]                                   # 契约中增加一个允许取值
    cp = tmp_path / "contract.yaml"
    cp.write_text(yaml.safe_dump(contract, allow_unicode=True), encoding="utf-8")
    st = {e["字段"]: e["确认状态"] for e in bd.build(contract_path=cp, status_path=sp)[0]}
    assert st["status"] == "待复核"


def test_field_removed_from_contract_is_reported_stale(tmp_path):
    contract = bd._load(bd.CONTRACT)
    contract["fields"] = [f for f in contract["fields"] if f["name"] != "closed_at"]
    cp = tmp_path / "contract.yaml"
    cp.write_text(yaml.safe_dump(contract, allow_unicode=True), encoding="utf-8")
    _, stale = bd.build(contract_path=cp)
    assert stale == ["trouble_tickets.closed_at"]


def test_layer_dimensions_that_are_not_confirmed_are_listed():
    entries, _ = bd.build()
    out = bd.unconfirmed_in_layer(ROOT / "semantic" / "semantic_layer.yaml", entries)
    assert ("trouble_tickets", "status", "待确认") in out
