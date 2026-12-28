"""执行器的冒烟测试。表16-28的十一个场景由读者补全。"""
from approval import approve
from dispatch_flow import make_db, make_tools, propose, state_of, step
from executor import execute
from final_state import check_final_state

T, P = "TT-2026000517", "P-30218"


def approved_flow():
    db = make_db()
    d = propose(db, "F1", T, P, "agent", now=0)
    assert approve(db, "F1:approval", "alice", d, 10)
    assert step(db, "F1", "批准")
    return db


def test_normal_path():
    db = approved_flow()
    assert execute(db, "F1", make_tools(db), now=20) == "completed"
    assert check_final_state(db, "F1", T, P) == []
    assert execute(db, "F1", make_tools(db), now=21) == "未执行"   # 重复执行


def test_object_changed_after_approval():
    db = approved_flow()
    db.execute("UPDATE stock SET version=version+1")
    assert execute(db, "F1", make_tools(db), now=20) == "待重新提案"
    assert state_of(db, "F1") == "待重新提案"
    assert db.execute("SELECT count(*) FROM reservations").fetchone()[0] == 0
