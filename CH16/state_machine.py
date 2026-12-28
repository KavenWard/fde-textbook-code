import sqlite3
 
TRANSITIONS = {  # (当前状态, 事件) -> 新状态
    ("已创建", "校验通过"): "等待批准",
    ("等待批准", "批准"): "执行中",
    ("等待批准", "拒绝"): "已拒绝",
    ("执行中", "成功"): "已完成",
    ("执行中", "失败"): "失败待处理",
}
 
 
def apply_event(db, flow_id, event, seen_version=None):
    """返回(是否转移, 说明)，非法转移与冲突都拒绝并记录"""
    sql = "SELECT state, version FROM flow WHERE id=?"
    row = db.execute(sql, (flow_id,)).fetchone()
    if row is None:
        raise LookupError("流程不存在")
    state, ver = row
    new = TRANSITIONS.get((state, event))
    if new is None:
        note = "拒绝：非法转移"
    elif seen_version is not None and seen_version != ver:
        note = "拒绝：所见版本已过期"
    else:  # 条件更新：版本未变才写入
        cur = db.execute(
            "UPDATE flow SET state=?, version=version+1 "
            "WHERE id=? AND version=?", (new, flow_id, ver))
        note = new if cur.rowcount == 1 else "拒绝：并发冲突"
    db.execute("INSERT INTO log VALUES (?,?,?,?)",
               (flow_id, state, event, note))
    db.commit()
    return note == new, note
