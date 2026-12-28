import sqlite3
from approval import digest, approve, consume


def make():
    db = sqlite3.connect(":memory:")
    db.execute("CREATE TABLE approval (id TEXT PRIMARY KEY, status TEXT,"
               " proposer TEXT, approver TEXT, digest TEXT,"
               " expires_at INT, decided_at INT)")
    d = digest("reserve_part", {"part": "P-X", "qty": 1}, 7, "svc")
    db.execute("INSERT INTO approval VALUES"
               " ('A1','pending','agent',NULL,?,100,NULL)", (d,))
    return db, d


def status(db):
    return db.execute("SELECT status FROM approval").fetchone()[0]


def test_approve_once_only():
    db, d = make()
    assert approve(db, "A1", "alice", d, 50)
    assert not approve(db, "A1", "bob", d, 51)   # 已处理，不可再批


def test_expired_mismatch_and_self_approval_are_rejected():
    db, d = make()
    assert not approve(db, "A1", "alice", d, 100)      # 已过期
    assert not approve(db, "A1", "alice", "other", 50)  # 所见内容不同
    assert not approve(db, "A1", "agent", d, 50)        # 提出者自批
    assert status(db) == "pending"


def test_consume_requires_same_digest_and_is_single_use():
    db, d = make()
    approve(db, "A1", "alice", d, 50)
    changed = digest("reserve_part", {"part": "P-X", "qty": 2}, 7, "svc")
    assert not consume(db, "A1", changed, 60)   # 参数变了，批准不适用
    assert consume(db, "A1", d, 60)
    assert not consume(db, "A1", d, 60)         # 不能第二次使用


def test_digest_covers_caller_and_expiry_applies_at_consume():
    db, d = make()
    approve(db, "A1", "alice", d, 50)
    assert d != digest("reserve_part", {"part": "P-X", "qty": 1}, 7, "other")
    assert not consume(db, "A1", d, 100)   # 执行时已过期
