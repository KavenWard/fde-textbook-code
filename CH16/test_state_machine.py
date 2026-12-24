import sqlite3
from state_machine import apply_event


def make():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE flow (id TEXT PRIMARY KEY, state TEXT, version INT)")
    db.execute("CREATE TABLE log (id TEXT, state TEXT, event TEXT, note TEXT)")
    db.execute("INSERT INTO flow VALUES ('F1','已创建',0)")
    return db


def test_legal_path_and_version():
    db = make()
    assert apply_event(db, "F1", "校验通过") == (True, "等待批准")
    assert db.execute("SELECT version FROM flow").fetchone()[0] == 1


def test_illegal_transition_rejected_and_logged():
    db = make()
    ok, note = apply_event(db, "F1", "批准")  # 尚未校验就批准
    assert not ok and "非法" in note
    assert db.execute("SELECT state FROM flow").fetchone()[0] == "已创建"
    assert db.execute("SELECT count(*) FROM log").fetchone()[0] == 1


def test_stale_version_rejected():
    db = make()
    apply_event(db, "F1", "校验通过")  # 版本变为1
    ok, note = apply_event(db, "F1", "批准", seen_version=0)  # 批准人看到的是旧版本
    assert not ok and "过期" in note
    assert apply_event(db, "F1", "批准", seen_version=1)[0]


def test_conditional_update_blocks_race(monkeypatch):
    db = make()
    other = db  # 模拟读取之后、写入之前，另一方已更新同一行
    real = db.execute
    class Wrap:
        def __init__(s, c): s.c = c
        def execute(s, sql, *a):
            if sql.startswith("UPDATE"):
                real("UPDATE flow SET version=version+1 WHERE id='F1'")
            return real(sql, *a)
        def commit(s): s.c.commit()
    ok, note = apply_event(Wrap(db), "F1", "校验通过")
    assert not ok and "并发" in note
