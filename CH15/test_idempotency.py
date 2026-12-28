import pytest
from idempotency import IdempotencyStore
 
KEY = "k" * 16
P = {"ticket_id": "TT-0000000001", "text": "核对"}
 
def test_crash_after_write_does_not_duplicate():
    notes, store = [], IdempotencyStore()
    def action(p):
        notes.append(p["text"])
        raise RuntimeError("写入后崩溃")        # 副作用已发生，结果没有返回
    with pytest.raises(RuntimeError):
        store.run(KEY, P, action)
    r = store.run(KEY, P, action)               # 用同一个键重试
    assert r["error"]["type"] == "conflict" and len(notes) == 1
 
def test_timeout_marks_state_unknown():
    store = IdempotencyStore()
    def slow(p):
        raise TimeoutError("下游超时")
    with pytest.raises(TimeoutError):
        store.run(KEY, P, slow)
    assert store.records[KEY]["state"] == "unknown"   # 不自动重发，交给对账
 
def test_replay_returns_first_result():
    store, n = IdempotencyStore(), []
    first = store.run(KEY, P, lambda q: n.append(1) or {"ok": True})
    assert store.run(KEY, P, lambda q: n.append(1)) == first and len(n) == 1
