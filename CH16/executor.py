from approval import consume
from saga import run_saga
from dispatch_flow import step, state_of, current_digest, EVENT
 
def execute(db, fid, tools, now, resume=False):
    """先抢占，再复核并消耗批准，最后按补偿式流程写入；resume须已取得独占恢复权"""
    if resume:               # 崩溃恢复：状态已是执行中
        if state_of(db, fid) != "执行中":
            return "未执行"
    elif not step(db, fid, "开始"):  # 只有一个执行者能抢占
        return "未执行"
    aid, part, ticket = db.execute(
        "SELECT approval, part, ticket FROM flow WHERE id=?",
        (fid,)).fetchone()
    ap = db.execute("SELECT status FROM approval WHERE id=?",
                    (aid,)).fetchone()[0]
    d = current_digest(db, part, ticket)
    if ap not in {"approved", "consumed"}:
        return "未执行"
    if ap == "approved" and not consume(db, aid, d, now):
        step(db, fid, "复核失败")  # 批准后对象已变化
        return "待重新提案"
    kr, kd = fid + ":reserve", fid + ":dispatch"
    steps = [
        ("预留", lambda: tools["reserve"](kr, part, ticket),
         lambda: tools["release"](kr)),
        ("派单", lambda: tools["dispatch"](kd, ticket),
         lambda: tools["undispatch"](kd)),
    ]
    st = run_saga(steps, {})  # 仅示意调用关系，持久恢复见正文要求
    step(db, fid, EVENT[st["status"]])
    return st["status"]
