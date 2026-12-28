"""表13-28的故障注入。每项写明期望行为；使用替身嵌入与替身生成。"""
import copy
import shutil

import pytest

from hezhong_ops.retrieval import corpus
from hezhong_ops.retrieval.service import NO_IDENTIFIER, Service, Unavailable
from hezhong_ops.retrieval.visibility import NO_ANSWER, make_allow
from hezhong_ops.retrieval.citation import FAILED

OPEN, ALL = ["内部"], ["内部", "受限"]
Q_BOARD = "型号E传输单板怎么更换"
Q_FAN = "ALM-0601如何处置"


@pytest.fixture()
def svc():
    return Service()


def docs_of(svc, result):
    return {svc.records[c]["doc_id"] for c in result["trace"].get("selected", [])}


def test_revoked_permission(svc):
    assert "KB-MAN-06" in docs_of(svc, svc.ask(Q_BOARD, ALL))
    r = svc.ask(Q_BOARD, OPEN)
    assert "KB-MAN-06" not in docs_of(svc, r) and "静电手环" not in r["text"]


def test_permission_revoked_between_retrieval_and_answer(svc):
    def revoke(_):
        svc.registry["KB-MAN-06"]["label"] = "严格受限"
    r = svc.ask(Q_BOARD, ALL, on_answer=revoke)
    assert r["status"] == "citation_failed" and r["text"] == FAILED


def test_withdrawal_not_propagated_to_index(svc):
    assert svc.reconcile() == []
    svc.registry["KB-MAN-05"]["status"] = "已撤回"          # 只改登记表，不重建索引
    assert svc.reconcile()
    r = svc.ask(Q_FAN, OPEN)
    assert r["status"] == "no_evidence" and "滤网" not in r["text"]


def test_holdout_document_is_quarantined(svc):
    registry, docs, cfg = corpus.load()
    registry["RP-HOLDOUT-01"] = dict(registry["KB-MAN-05"], doc_id="RP-HOLDOUT-01")
    docs["RP-HOLDOUT-01"] = "## 复盘 留出答案\n型号D，目标输出。"
    ok, quarantine = corpus.ingest(registry, docs, set(cfg["holdout_docs"]))
    assert all(c.doc_id != "RP-HOLDOUT-01" for c in ok)
    assert any(q[0] == "RP-HOLDOUT-01" for q in quarantine)


def test_superseded_version_hidden_unless_asked(svc):
    r = svc.ask("型号C整流模块最多复位几次", OPEN)
    assert docs_of(svc, r) == {"KB-MAN-04"}
    ids, _, _ = svc.retrieve("型号C整流模块旧版手册的复位次数", OPEN)
    assert "KB-MAN-03" in {svc.records[i]["doc_id"] for i in ids}


def test_two_manuals_conflict(svc):
    r = svc.ask("型号A蓄电池电压低的转人工门限是多少", OPEN)
    assert r["status"] == "conflict" and r["handoff"]
    assert "46.0V" in r["text"] and "45.0V" in r["text"]
    other = svc.ask("型号A告警ALM-0418的门限是多少", OPEN)
    assert other["status"] == "answered"                    # 同一张表中的无争议告警
    b = svc.ask("型号B蓄电池电压低的转人工门限是多少", OPEN)    # 补充页不适用型号B
    assert b["status"] == "answered" and "45.0V" not in b["text"]


def test_conflict_party_invisible_gives_no_evidence(svc):
    svc.registry["KB-MAN-02"]["label"] = "受限"
    r = svc.ask("型号A蓄电池电压低的转人工门限是多少", OPEN)
    assert r["status"] == "no_evidence" and "46.0V" not in r["text"]


@pytest.mark.parametrize("change", [
    lambda a: a["claims"][0].update(cites=["not-in-context"]),
    lambda a: a["claims"][0].update(quote="改写过的摘录"),
    lambda a: a["claims"][0].update(quote=None),             # 本类内容须提供原文摘录
])
def test_bad_citation_fails_closed(svc, change):
    r = svc.ask(Q_FAN, OPEN, on_answer=change)
    assert r["status"] == "citation_failed" and r["text"] == FAILED and r["handoff"]


def test_embedding_version_mismatch(svc):
    cfg = copy.deepcopy(svc.cfg)
    cfg["embed"]["model"] = "another-model"
    with pytest.raises(Unavailable):
        svc.check_start(cfg)


def test_missing_label_is_invisible(svc):
    del svc.registry["KB-MAN-05"]["label"]
    cid = next(c for c, r in svc.records.items() if r["doc_id"] == "KB-MAN-05")
    rec = svc.current()[cid]
    rec.pop("label")
    assert not make_allow(OPEN, today="2026-12-01")(rec)


def test_vector_service_down_does_not_fall_back(svc):
    def down(_):
        raise ConnectionError("stopped")
    svc.embed = down
    r = svc.ask(Q_FAN, OPEN)
    assert r["status"] == "fault" and r["handoff"] and r["text"] != NO_ANSWER


def test_expired_high_risk_content_is_taken_down(svc):
    assert svc.ask(Q_FAN, OPEN)["status"] == "answered"
    assert svc.ask(Q_FAN, OPEN, today="2027-03-01")["status"] == "no_evidence"


def test_single_source_experience(svc):
    ids, _, _ = svc.retrieve("型号C整流模块临时处置", OPEN)
    assert "KB-EXP-02" not in {svc.records[i]["doc_id"] for i in ids}   # 可能导致操作后果
    r = svc.ask("型号A蓄电池电压低时的核对次序", OPEN)
    assert "KB-EXP-01" in docs_of(svc, r) and "单一来源" in r["text"]


def test_invisible_and_unknown_identifier_look_the_same(svc):
    svc.registry["KB-MAN-05"]["label"] = "受限"
    hidden = svc.ask(Q_FAN, OPEN)["text"]
    unknown = svc.ask("告警ALM-9999怎么处理", OPEN)["text"]
    assert hidden == unknown == NO_IDENTIFIER
