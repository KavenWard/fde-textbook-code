import hashlib, json
 
 
def digest(tool, params, version, caller):
    """动作摘要：工具、完整参数、对象版本、受信调用者身份"""
    body = json.dumps([tool, params, version, caller],
                      sort_keys=True, allow_nan=False)
    return hashlib.sha256(body.encode()).hexdigest()
 
 
def approve(db, aid, approver, seen, now):
    """批准的唯一入口；条件不符则不更新任何行"""
    cur = db.execute(
        "UPDATE approval SET status='approved',"
        " approver=?, decided_at=?"
        " WHERE id=? AND status='pending' AND expires_at>?"
        " AND digest=? AND proposer<>?",
        (approver, now, aid, now, seen, approver))
    db.commit()
    return cur.rowcount == 1
 
 
def consume(db, aid, current, now):
    """执行前一次性消耗；摘要须与批准时一致，且批准未过期"""
    cur = db.execute(
        "UPDATE approval SET status='consumed'"
        " WHERE id=? AND status='approved' AND digest=?"
        " AND expires_at>?",
        (aid, current, now))
    db.commit()
    return cur.rowcount == 1
